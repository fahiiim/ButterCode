from setuptools import find_packages, setup


setup(
    name="buttercode",
    version="0.1.0",
    description="ButterCode AI-powered coding assistant backend",
    python_requires=">=3.10",
    packages=find_packages(include=["buttercode", "buttercode.*"]),
    install_requires=[
        "fastapi>=0.110.0",
        "uvicorn[standard]>=0.27.0",
        "httpx>=0.27.0",
        "pydantic>=2.0.0",
        "python-dotenv",
        "click",
        "rich",
        "langchain>=0.2.0",
        "langchain-community",
        "sse-starlette",
        "groq",
        "together",
        "psutil",
    ],
    entry_points={
        "console_scripts": [
            "buttercode=buttercode.cli:main",
        ]
    },
)
