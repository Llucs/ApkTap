from dataclasses import dataclass


@dataclass
class App:
    name: str
    url: str
    package: str = ""


@dataclass
class Version:
    name: str
    url: str


@dataclass
class Variant:
    version: str
    arch: str
    dpi: str
    android: str
    type: str
    url: str
