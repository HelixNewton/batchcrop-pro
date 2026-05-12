"""Setup for BatchCrop Pro."""

from setuptools import setup, find_packages

setup(
    name="batchcrop-pro",
    version="1.0.0",
    description="Professional batch image cropping for Linux",
    author="BatchCrop Pro",
    python_requires=">=3.11",
    packages=find_packages(),
    install_requires=[
        "PyQt6>=6.4.0",
        "Pillow>=10.0.0",
        "click>=8.1.0",
    ],
    extras_require={
        "smart": ["opencv-python>=4.8.0", "numpy>=1.24.0"],
    },
    entry_points={
        "console_scripts": [
            "batchcrop=main:main",
            "batchcrop-cli=cli:cli",
        ],
        "gui_scripts": [
            "batchcrop-pro=main:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: POSIX :: Linux",
        "Topic :: Multimedia :: Graphics",
    ],
)
