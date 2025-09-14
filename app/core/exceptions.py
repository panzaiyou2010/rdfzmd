from fastapi import HTTPException

class AppError(HTTPException):
    def __init__(self, code: str, status_code: int = 400, message: str | None = None, details: dict | None = None):
        super().__init__(status_code=status_code, detail={
            "code": code,
            "message": message or code,
            "details": details or {}
        })
