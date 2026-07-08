from setuptools import setup, find_packages

setup(
    name="apktap",
    version="1.0.0",
    packages=find_packages(include=["apktap*"]),
    install_requires=[],
    extras_require={
        "headless": ["playwright>=1.40"],
    },
    entry_points={
        "console_scripts": [
            "apktap = apktap.cli:main",
        ],
    },
)
