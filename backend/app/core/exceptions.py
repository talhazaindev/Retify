class RetifyException(Exception):
    pass

class IngestionError(RetifyException):
    pass

class ExtractionError(RetifyException):
    pass

class SchemaDetectionError(RetifyException):
    pass

class StandardizationError(RetifyException):
    pass

class EntityMatchingError(RetifyException):
    pass

class WarehouseError(RetifyException):
    pass

class SQLGenerationError(RetifyException):
    pass

class ValidationError(RetifyException):
    pass