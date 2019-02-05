from setuptools import setup, find_packages

setup(
    name='tomograph_db_models',
    version='1.0',
    packages=find_packages(),
    install_requires=['flask', 'flask-sqlalchemy'],
)