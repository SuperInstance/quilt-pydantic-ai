from setuptools import setup, find_packages

setup(
    name="quilt-pydantic-ai",
    version="0.1.0",
    description="Quilt as a Pydantic-AI type-safe agent. The modern equivalent of Tutor.",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    python_requires=">=3.11",
    install_requires=[
        "pydantic>=2.5",
    ],
    extras_require={
        "ai": ["pydantic-ai>=0.0.14"],
    },
    license="Apache-2.0",
)
