import uvicorn
from app.core.config import get_settings
settings = get_settings()
if __name__ == '__main__':
    import os
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', '8000'))
    uvicorn.run('app.main:app', host=host, port=port, reload=settings.DEBUG, log_level=settings.LOG_LEVEL.lower())