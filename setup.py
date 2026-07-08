from setuptools import setup, find_packages

setup(
    name="apktap",
    version="1.0.0",
    packages=find_packages(include=["apktap*"]),
    install_requires=[
        "requests>=2.28",
        "beautifulsoup4>=4.11",
        "lxml>=4.9",
    ],
    entry_points={
        "console_scripts": [
            "apktap = apktap.cli:main",
        ],
    },
)
