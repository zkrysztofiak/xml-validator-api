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
import re
import ssl
import urllib.request
from urllib.parse import urljoin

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


class SchemaResolver(ET.Resolver):
    """
    Custom lxml resolver that fetches external schema URLs over the network
    and caches them locally on disk to avoid repeated downloads.

    Downloaded XSD files have their relative schemaLocation attributes
    rewritten to absolute URLs so that lxml's XMLSchema compiler can
    resolve transitive dependencies without a custom resolver context.
    """

    def __init__(self, cache_dir: str = "./xsd_schemas/.cache", timeout: int = 30):
        super().__init__()
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout
        self._failed: set = set()
        # Allow connections to servers with misconfigured / self-signed certs
        self._ssl_ctx = ssl.create_default_context()
        self._ssl_ctx.check_hostname = False
        self._ssl_ctx.verify_mode = ssl.CERT_NONE

    # -- internal helpers -----------------------------------------------------

    def _url_to_cache_path(self, url: str) -> Path:
        """Map a URL to a deterministic local cache path preserving directory structure."""
        stripped = url.split("://", 1)[-1]
        return self.cache_dir / stripped

    @staticmethod
    def _absolutize_schema_locations(content: bytes, base_url: str) -> bytes:
        """Rewrite relative schemaLocation values to absolute URLs."""
        text = content.decode("utf-8")
        base_dir = base_url.rsplit("/", 1)[0] + "/"

        def _replace(match: re.Match) -> str:
            prefix = match.group(1)
            loc = match.group(2)
            if not loc.startswith(("http://", "https://")):
                return f'{prefix}"{urljoin(base_dir, loc)}"'
            return match.group(0)

        text = re.sub(r'(schemaLocation\s*=\s*)"([^"]+)"', _replace, text)
        return text.encode("utf-8")

    def _fetch_and_cache(self, url: str) -> Optional[bytes]:
        """Download *url*, absolutize relative refs, cache on disk."""
        if url in self._failed:
            return None

        cache_path = self._url_to_cache_path(url)
        if cache_path.exists():
            logger.debug(f"Schema cache hit: {url}")
            return cache_path.read_bytes()

        logger.info(f"Downloading external schema: {url}")
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "xml-validator-api/1.0"}
            )
            with urllib.request.urlopen(
                req, timeout=self.timeout, context=self._ssl_ctx
            ) as resp:
                data = resp.read()
            data = self._absolutize_schema_locations(data, url)
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_bytes(data)
            logger.info(f"Cached external schema: {url}")
            return data
        except Exception as e:
            logger.warning(f"Failed to download external schema {url}: {e}")
            self._failed.add(url)
            return None

    # -- lxml Resolver interface ----------------------------------------------

    def resolve(self, system_url, public_id, context):
        """Intercept HTTP(S) schema URLs, fetch & cache them."""
        if system_url and system_url.startswith(("http://", "https://")):
            data = self._fetch_and_cache(system_url)
            if data is not None:
                return self.resolve_string(data, system_url)
        return None


class XMLValidator:
    """Handles XML validation against multiple XSD schemas"""
    
    def __init__(self, xsd_directory: str = "./xsd_schemas"):
        self.xsd_directory = Path(xsd_directory)
        self.resolver = SchemaResolver(
            cache_dir=str(self.xsd_directory / ".cache")
        )
        self.schemas = self._load_schemas()
        
    def _load_schemas(self) -> dict:
        """Load all XSD schemas from directory"""
        schemas = {}
        self.failed_schemas = {}
        
        if not self.xsd_directory.exists():
            logger.warning(f"XSD directory {self.xsd_directory} does not exist. Creating it.")
            self.xsd_directory.mkdir(parents=True, exist_ok=True)
            return schemas
        
        for xsd_file in self.xsd_directory.glob("*.xsd"):
            try:
                parser = ET.XMLParser(no_network=False)
                parser.resolvers.add(self.resolver)
                schema_doc = ET.parse(str(xsd_file), parser)
                schema = ET.XMLSchema(schema_doc)
                schemas[xsd_file.name] = schema
                logger.info(f"Loaded schema: {xsd_file.name}")
            except Exception as e:
                error_msg = str(e)
                logger.error(f"Failed to load schema {xsd_file.name}: {error_msg}")
                self.failed_schemas[xsd_file.name] = error_msg
        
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
        "failed_schemas": validator.failed_schemas if hasattr(validator, 'failed_schemas') else {},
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
