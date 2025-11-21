from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="med-aider2-mcp",
    version="1.0.0",
    author="Med-Aider2 Team",
    author_email="team@med-aider2.com",
    description="基于Model Context Protocol的EMR系统工具包",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/med-aider2/med-aider2-mcp",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Healthcare Industry",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Scientific/Engineering :: Medical Science Apps.",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    python_requires=">=3.8",
    install_requires=[
        "modelcontextprotocol>=0.1.0",
        "pydantic>=2.0.0",
        "typing-extensions>=4.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "black>=23.0.0",
            "isort>=5.12.0",
            "mypy>=1.0.0",
        ],
        "test": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "pytest-cov>=4.0.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "med-aider2-mcp=mcp_package.cli:main",
        ],
    },
    package_data={
        "mcp_package": ["data/patient_records/*.json"],
    },
    include_package_data=True,
    keywords=[
        "mcp",
        "model-context-protocol",
        "emr",
        "healthcare",
        "medical",
        "electronic-medical-records",
        "ai",
        "llm",
    ],
    project_urls={
        "Bug Reports": "https://github.com/med-aider2/med-aider2-mcp/issues",
        "Source": "https://github.com/med-aider2/med-aider2-mcp",
        "Documentation": "https://med-aider2.github.io/med-aider2-mcp/",
    },
)
