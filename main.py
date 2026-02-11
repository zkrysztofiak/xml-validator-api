"""
FastAPI application for XML validation against multiple XSD schemas.
Validates XML and returns ALL validation errors, not just the first one.
"""

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional
import lxml.etree as ET
from pathlib import Path
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="XML Validator API",
    description="Validate XML files against multiple XSD schemas and get comprehensive error reports",
    version="1.0.0"
)


class ValidationError(BaseModel):
    """Single validation error"""
    line: Optional[int] = None
    column: Optional[int] = None
    message: str
    schema_file: str
    error_type: str  # 'schema' or 'wellformed'


class ValidationReport(BaseModel):
    """Complete validation report"""
    is_valid: bool
    xml_filename: str
    total_errors: int
    errors: List[ValidationError]
    schemas_checked: List[str]


class XMLValidator:
    """Handles XML validation against multiple XSD schemas"""
    
    def __init__(self, xsd_directory: str = "./xsd_schemas"):
        self.xsd_directory = Path(xsd_directory)
        self.schemas = self._load_schemas()
        
    def _load_schemas(self) -> dict:
        """Load all XSD schemas from directory"""
        schemas = {}
        
        if not self.xsd_directory.exists():
            logger.warning(f"XSD directory {self.xsd_directory} does not exist. Creating it.")
            self.xsd_directory.mkdir(parents=True, exist_ok=True)
            return schemas
        
        for xsd_file in self.xsd_directory.glob("*.xsd"):
            try:
                schema_doc = ET.parse(str(xsd_file))
                schema = ET.XMLSchema(schema_doc)
                schemas[xsd_file.name] = schema
                logger.info(f"Loaded schema: {xsd_file.name}")
            except Exception as e:
                logger.error(f"Failed to load schema {xsd_file.name}: {e}")
        
        return schemas
    
    def validate(self, xml_content: bytes, filename: str) -> ValidationReport:
        """
        Validate XML against all loaded schemas.
        Collects ALL errors instead of stopping at first one.
        """
        all_errors = []
        schemas_checked = list(self.schemas.keys())
        
        # First check if XML is well-formed
        try:
            xml_doc = ET.fromstring(xml_content)
        except ET.XMLSyntaxError as e:
            # XML is not well-formed
            error = ValidationError(
                line=e.lineno if hasattr(e, 'lineno') else None,
                column=e.offset if hasattr(e, 'offset') else None,
                message=str(e),
                schema_file="N/A",
                error_type="wellformed"
            )
            return ValidationReport(
                is_valid=False,
                xml_filename=filename,
                total_errors=1,
                errors=[error],
                schemas_checked=[]
            )
        
        # If no schemas loaded, return success with warning
        if not self.schemas:
            logger.warning("No XSD schemas found. XML is well-formed but not validated.")
            return ValidationReport(
                is_valid=True,
                xml_filename=filename,
                total_errors=0,
                errors=[],
                schemas_checked=[]
            )
        
        # Validate against each schema and collect ALL errors
        for schema_name, schema in self.schemas.items():
            try:
                # Try to validate
                schema.assertValid(xml_doc)
            except ET.DocumentInvalid:
                # Schema validation failed - collect all errors from this schema
                error_log = schema.error_log
                for error in error_log:
                    validation_error = ValidationError(
                        line=error.line,
                        column=error.column,
                        message=error.message,
                        schema_file=schema_name,
                        error_type="schema"
                    )
                    all_errors.append(validation_error)
        
        is_valid = len(all_errors) == 0
        
        return ValidationReport(
            is_valid=is_valid,
            xml_filename=filename,
            total_errors=len(all_errors),
            errors=all_errors,
            schemas_checked=schemas_checked
        )


# Initialize validator
validator = XMLValidator()


@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "XML Validator API",
        "version": "1.0.0",
        "endpoints": {
            "POST /validate": "Upload XML file for validation",
            "GET /schemas": "List available XSD schemas",
            "GET /health": "Health check"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "schemas_loaded": len(validator.schemas)
    }


@app.get("/schemas")
async def list_schemas():
    """List all available XSD schemas"""
    return {
        "total_schemas": len(validator.schemas),
        "schemas": list(validator.schemas.keys()),
        "xsd_directory": str(validator.xsd_directory)
    }


@app.post("/validate", response_model=ValidationReport)
async def validate_xml(file: UploadFile = File(...)):
    """
    Validate uploaded XML file against all XSD schemas.
    
    Returns a comprehensive report with ALL validation errors found.
    """
    # Check file extension
    if not file.filename.endswith('.xml'):
        raise HTTPException(
            status_code=400,
            detail="File must be an XML file (.xml extension)"
        )
    
    try:
        # Read file content
        xml_content = await file.read()
        
        # Validate
        report = validator.validate(xml_content, file.filename)
        
        # Log result
        if report.is_valid:
            logger.info(f"✓ {file.filename} is valid")
        else:
            logger.warning(f"✗ {file.filename} has {report.total_errors} error(s)")
        
        return report
        
    except Exception as e:
        logger.error(f"Validation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Validation failed: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
