from buttercode.main import app

__all__ = ["app"]

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("buttercode.main:app", host="127.0.0.1", port=8765, log_level="info")
