import os
import time
from flask import Flask, request, url_for, jsonify, render_template, json
from flask_api import FlaskAPI, status, exceptions
#from tomograph_db_models import db, models
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.sql import select, update, delete
from sqlalchemy import update, delete
from pprint import pprint
from sqlalchemy.orm.attributes import flag_modified
import datetime
from sqlalchemy.dialects.postgresql import DOUBLE_PRECISION
from pprint import pprint
import json

app = FlaskAPI(__name__)
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
db.init_app(app)


class CountryInfo(db.Model):
    __tablename__ = 'countryinfo'

    iso_alpha2 = db.Column(db.CHAR(2), primary_key=True)
    iso_alpha3 = db.Column(db.CHAR(3), nullable=True)
    iso_numeric = db.Column(db.Integer, nullable=True)
    fips_code = db.Column(db.VARCHAR(3), nullable=True)
    name = db.Column(db.VARCHAR(200), nullable=True, unique=True)
    capital = db.Column(db.VARCHAR(200), nullable=True)
    areainsqkm = db.Column(DOUBLE_PRECISION, nullable=True)
    population = db.Column(db.Integer, nullable=True)
    continent = db.Column(db.VARCHAR(2), nullable=True)
    tld = db.Column(db.VARCHAR(10), nullable=True)
    currencycode = db.Column(db.VARCHAR(3), nullable=True)
    currencyname = db.Column(db.VARCHAR(20), nullable=True)
    phone = db.Column(db.VARCHAR(20), nullable=True)
    postalcode = db.Column(db.VARCHAR(100), nullable=True)
    postalcoderegex = db.Column(db.VARCHAR(200), nullable=True)
    languages = db.Column(db.VARCHAR(200), nullable=True)
    geonameid = db.Column(db.Integer, nullable=True)
    neighbors = db.Column(db.VARCHAR(50), nullable=True)
    equivfipscode = db.Column(db.VARCHAR(3), nullable=True)


class Geoname(db.Model):
    __tablename__ = 'geoname'

    geonameid = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=True, index=True)
    asciiname = db.Column(db.String(200), nullable=True, index=True)
    alternatenames = db.Column(db.Text, nullable=True)
    latitude = db.Column(DOUBLE_PRECISION, nullable=True)
    longitude = db.Column(DOUBLE_PRECISION, nullable=True)
    fclass = db.Column(db.CHAR(1), nullable=True)
    fcode = db.Column(db.VARCHAR(10), nullable=True)
    country = db.Column(db.ForeignKey('countryinfo.iso_alpha2'), nullable=True)
    cc2 = db.Column(db.VARCHAR(120), nullable=True)
    admin1 = db.Column(db.VARCHAR(20), nullable=True)
    admin2 = db.Column(db.VARCHAR(80), nullable=True)
    admin3 = db.Column(db.VARCHAR(20), nullable=True)
    admin4 = db.Column(db.VARCHAR(20), nullable=True)
    population = db.Column(db.BigInteger, nullable=True)
    elevation = db.Column(db.Integer, nullable=True)
    gtopo30 = db.Column(db.Integer, nullable=True)
    timezone = db.Column(db.VARCHAR(40), nullable=True)
    moddate = db.Column(db.DateTime, nullable=True, default=datetime.datetime.utcnow)

    country_rel = db.relationship('CountryInfo', backref='geoname',
                                  primaryjoin='Geoname.country == CountryInfo.iso_alpha2')


PmcAuthorId = db.Sequence('pmc_authors_id_seq', start=1)


class PmcAuthor(db.Model):
    __tablename__ = 'pmc_authors'

    id = db.Column(db.BigInteger, PmcAuthorId, primary_key=True, autoincrement=True)
    name = db.Column(db.Text, nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    email = db.Column(db.Text)


class PmcAuthorNote(db.Model):
    __tablename__ = 'pmc_authors_notes'
    text = db.Column(db.Text, nullable=False)
    type = db.Column(db.Text, primary_key=True)
    authors = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    data_id = db.Column(db.ForeignKey('pmc_data.id'), nullable=False, primary_key=True)

    data = db.relationship('PmcData', backref='pmc_authors_notes',
                           primaryjoin='PmcAuthorNote.data_id == PmcData.id')


class PmcData(db.Model):
    __tablename__ = 'pmc_data'

    id = db.Column(db.Text, primary_key=True)
    title = db.Column(db.Text, nullable=False)
    journal = db.Column(db.Text, nullable=True)
    abstract = db.Column(db.Text, nullable=True)
    url = db.Column(db.Text, nullable=False)
    doi = db.Column(db.Text, nullable=True)
    publish_date = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    file_urls = db.Column(db.ARRAY(db.TEXT()), nullable=False)
    authors = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    keywords = db.Column(db.ARRAY(db.Text), nullable=False)
    body = db.Column(db.JSON, nullable=False)
    figures = db.Column(db.JSON, nullable=False)
    correspondence = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    embargo = db.Column(db.DateTime, nullable=True)


PubmedAuthorId = db.Sequence('pubmed_authors_id_seq', start=1)


class PubmedAuthor(db.Model):
    __tablename__ = 'pubmed_authors'
    __table_args__ = (
        db.UniqueConstraint('first_name', 'last_name', 'initials', name='author_full_name_unique_idx'),
    )

    id = db.Column(db.BigInteger, PubmedAuthorId, primary_key=True, autoincrement=True)
    first_name = db.Column(db.Text, nullable=False)
    last_name = db.Column(db.Text, nullable=False)
    initials = db.Column(db.Text, nullable=False)
    email = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)


class PubmedAuthorNote(db.Model):
    __tablename__ = 'pubmed_authors_notes'
    text = db.Column(db.Text, nullable=False, primary_key=True)
    type = db.Column(db.Text, primary_key=True)
    authors = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    data_id = db.Column(db.ForeignKey('pubmed_data.id'), nullable=False, primary_key=True)

    data = db.relationship('PubmedData', backref='pubmed_authors_notes',
                           primaryjoin='PubmedAuthorNote.data_id == PubmedData.id')


class PubmedData(db.Model):
    __tablename__ = 'pubmed_data'

    id = db.Column(db.BigInteger, primary_key=True)
    journal = db.Column(db.JSON, nullable=False)
    doi = db.Column(db.Text, nullable=True)
    title = db.Column(db.Text, nullable=False)
    abstract = db.Column(db.Text, nullable=False)
    links = db.Column(db.ARRAY(db.TEXT()), nullable=False)
    url = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    figures = db.Column(db.JSON, nullable=False)
    authors = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    mesh_terms = db.Column(db.ARRAY(db.Text), nullable=False)
    substances = db.Column(db.ARRAY(db.Text), nullable=False)
    grant_support = db.Column(db.ARRAY(db.Text), nullable=False)
    publication_type = db.Column(db.ARRAY(db.Text), nullable=False)
    keywords = db.Column(db.ARRAY(db.Text), nullable=False)
    language = db.Column(db.Text, nullable=False)
    publish_date = db.Column(db.Date, nullable=True)
    article_date = db.Column(db.Date, nullable=True)
    aux = db.Column(db.JSON, nullable=False)
    correspondence = db.Column(db.ARRAY(db.BIGINT()), nullable=True)


class PubmedGrant(db.Model):
    __tablename__ = 'pubmed_grants'

    id = db.Column(db.Text, primary_key=True)
    acronym = db.Column(db.Text, nullable=True)
    agency = db.Column(db.Text, nullable=True)
    country = db.Column(db.Text, nullable=True)


class PubmedMeshDescriptor(db.Model):
    __tablename__ = 'pubmed_mesh_descriptors'

    id = db.Column(db.Text, primary_key=True)
    name = db.Column(db.Text, nullable=False)
    qualifier_id = db.Column(db.ForeignKey('pubmed_mesh_qualifiers.id'), nullable=True)

    qualifier = db.relationship('PubmedMeshQualifier', backref='pubmed_mesh_descriptors',
                                primaryjoin='PubmedMeshDescriptor.qualifier_id == PubmedMeshQualifier.id')


class PubmedMeshQualifier(db.Model):
    __tablename__ = 'pubmed_mesh_qualifiers'

    id = db.Column(db.Text, primary_key=True)
    name = db.Column(db.Text, nullable=False)


class PubmedPublicationType(db.Model):
    __tablename__ = 'pubmed_publication_types'

    id = db.Column(db.Text, primary_key=True)
    name = db.Column(db.Text, nullable=False)


class PubmedSubstance(db.Model):
    __tablename__ = 'pubmed_substances'

    id = db.Column(db.Text, primary_key=True)
    name = db.Column(db.Text, nullable=False)


class ScholarAuthor(db.Model):
    __tablename__ = 'scholar_authors'

    id = db.Column(db.Text, primary_key=True)
    short_name = db.Column(db.Text, nullable=False)
    full_name = db.Column(db.Text, nullable=False)
    university = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    email_domain = db.Column(db.Text, nullable=False)
    tags = db.Column(db.ARRAY(db.Text), nullable=False)
    citations = db.Column(db.JSON, nullable=False)


ScholarDataId = db.Sequence('scholar_data_id_seq', start=1)


class ScholarData(db.Model):
    __tablename__ = 'scholar_data'

    id = db.Column(db.BigInteger, ScholarDataId, index=True, unique=True, nullable=False,
                   autoincrement=True)
    title = db.Column(db.Text, nullable=False)
    url = db.Column(db.Text, nullable=False)
    source = db.Column(db.Text, nullable=True)
    type = db.Column(db.Text, nullable=True)
    related_url = db.Column(db.Text, nullable=True)
    versions = db.Column(db.Integer, nullable=True)
    versions_link = db.Column(db.Text, nullable=True)
    description = db.Column(db.Text, nullable=False)
    file_urls = db.Column(db.ARRAY(db.TEXT()), nullable=True)
    versions_links = db.Column(db.ARRAY(db.TEXT()), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    md5 = db.Column(db.Text, nullable=False, primary_key=True)
    authors = db.Column(db.ARRAY(db.Text), nullable=True)
    citations = db.Column(db.Integer, nullable=True)


ScienceDirectAffiliationId = db.Sequence('science_direct_affiliations_id_seq', start=1)


class ScienceDirectAffiliation(db.Model):
    __tablename__ = 'science_direct_affiliations'

    id = db.Column(db.Integer, ScienceDirectAffiliationId, primary_key=True, autoincrement=True)
    text = db.Column(db.Text, nullable=False, index=True)
    organization = db.Column(db.ARRAY(db.TEXT()), nullable=False)
    city = db.Column(db.Text, nullable=True)
    postal_code = db.Column(db.Text, nullable=True)
    country = db.Column(db.Text, nullable=True)


class ScienceDirectAuthor(db.Model):
    __tablename__ = 'science_direct_authors'

    scopus_id = db.Column(db.BigInteger, nullable=False, primary_key=True)
    first_name = db.Column(db.Text, nullable=False)
    last_name = db.Column(db.Text, nullable=False)
    institution = db.Column(db.Text, nullable=True)
    h_index = db.Column(db.Numeric(6, 2), nullable=True)
    citations = db.Column(db.Integer, nullable=True)
    email = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    refreshed_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)


class ScienceDirectAuthorNote(db.Model):
    __tablename__ = 'science_direct_authors_notes'
    text = db.Column(db.Text, nullable=False, primary_key=True)
    type = db.Column(db.Text, primary_key=True)
    authors = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    data_id = db.Column(db.ForeignKey('science_direct_data.id'), nullable=False, primary_key=True)
    affiliations_id = db.Column(db.ForeignKey('science_direct_affiliations.id'), nullable=True)

    data = db.relationship('ScienceDirectData', backref='science_direct_authors_notes',
                           primaryjoin='ScienceDirectAuthorNote.data_id == ScienceDirectData.id')
    affiliation = db.relationship('ScienceDirectAffiliation', backref='science_direct_authors_notes',
                                  primaryjoin='ScienceDirectAuthorNote.affiliations_id == ScienceDirectAffiliation.id')


class ScienceDirectData(db.Model):
    __tablename__ = 'science_direct_data'

    id = db.Column(db.Text, primary_key=True)
    journal = db.Column(db.JSON, nullable=False)
    ids = db.Column(db.JSON, nullable=False)
    title = db.Column(db.Text, nullable=False)
    abstracts = db.Column(db.JSON, nullable=False)
    url = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    figures = db.Column(db.JSON, nullable=True)
    authors = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    keywords = db.Column(db.ARRAY(db.Text), nullable=True)
    abbreviations = db.Column(db.ARRAY(db.Text), nullable=True)
    publish_date = db.Column(db.Date, nullable=False)
    available_date = db.Column(db.Date, nullable=True)
    received_date = db.Column(db.Date, nullable=True)
    topics = db.Column(db.ARRAY(db.INTEGER()), nullable=True)
    attachments = db.Column(db.JSON, nullable=True)
    outline = db.Column(db.JSON, nullable=True)
    file_urls = db.Column(db.ARRAY(db.TEXT()), nullable=True)
    correspondence = db.Column(db.ARRAY(db.BIGINT()), nullable=True)


ScienceDirectTopicId = db.Sequence('science_direct_topics_id_seq', start=1)


class ScienceDirectTopic(db.Model):
    __tablename__ = 'science_direct_topics'

    id = db.Column(db.Integer, ScienceDirectTopicId, primary_key=True, autoincrement=True)
    name = db.Column(db.Text, nullable=False, index=True)
    target_url = db.Column(db.Text, nullable=False)
    category = db.Column(db.Text, nullable=False)


class ScienceDirectAbbreviation(db.Model):
    __tablename__ = 'science_direct_abbreviations'
    abbreviation = db.Column(db.Text, nullable=False, primary_key=True)
    transcript = db.Column(db.Text, nullable=False)


class SemanticScholarAuthor(db.Model):
    __tablename__ = 'semantic_scholar_authors'

    id = db.Column(db.BigInteger, primary_key=True)
    first_name = db.Column(db.Text, nullable=False)
    last_name = db.Column(db.Text, nullable=False)
    middle_names = db.Column(db.ARRAY(db.Text), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_modified_date = db.Column(db.DateTime, nullable=False)
    h_index = db.Column(db.Numeric(6, 2), nullable=False)
    cited = db.Column(db.Integer, nullable=False)
    influental_citations = db.Column(db.Integer, nullable=False)
    cited_by_year_histogram = db.Column(db.JSON, nullable=False)


class SemanticScholarData(db.Model):
    __tablename__ = 'semantic_scholar_data'

    id = db.Column(db.Text, primary_key=True)
    sources = db.Column(db.ARRAY(db.Text), nullable=True)
    journal = db.Column(db.JSON, nullable=True)
    doi = db.Column(db.Text, nullable=True, unique=True)
    title = db.Column(db.Text, nullable=False)
    abstract = db.Column(db.Text, nullable=False)
    citations = db.Column(db.Integer, nullable=False)
    references = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    links = db.Column(db.JSON, nullable=False)
    url = db.Column(db.Text, nullable=False)
    json_url = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    file_urls = db.Column(db.ARRAY(db.TEXT()), nullable=True)
    figures = db.Column(db.JSON, nullable=True)
    entities = db.Column(db.ARRAY(db.BIGINT()), nullable=True)
    authors = db.Column(db.ARRAY(db.BIGINT()), nullable=False)


class SemanticScholarEntity(db.Model):
    __tablename__ = 'semantic_scholar_entities'

    id = db.Column(db.BigInteger, primary_key=True)
    name = db.Column(db.Text, nullable=False)
    slug = db.Column(db.Text, nullable=False)

#For API

MergedAuthorId = db.Sequence('merged_authors_id_seq', start=1)


class MergedAuthor(db.Model):
    __tablename__ = 'merged_authors'

    id = db.Column(db.BigInteger, MergedAuthorId, primary_key=True, autoincrement=True)
    first_name = db.Column(db.Text, nullable=False)
    last_name = db.Column(db.Text, nullable=False)
    cited = db.Column(db.Integer, nullable=False)
    email = db.Column(db.Text, nullable=True)

    scholar_id = db.Column(db.ForeignKey('scholar_authors.id'))
    semantic_scholar_id = db.Column(db.ForeignKey('semantic_scholar_authors.id'))
    pubmed_id = db.Column(db.ForeignKey('pubmed_authors.id'))
    pmc_id = db.Column(db.ForeignKey('pmc_authors.id'))
    scopus_id = db.Column(db.ForeignKey('science_direct_authors.scopus_id'))

    pmc = db.relationship('PmcAuthor', primaryjoin='MergedAuthor.pmc_id == PmcAuthor.id', backref='merged_authors')
    pubmed = db.relationship('PubmedAuthor', primaryjoin='MergedAuthor.pubmed_id == PubmedAuthor.id',
                             backref='merged_authors')
    scholar = db.relationship('ScholarAuthor', primaryjoin='MergedAuthor.scholar_id == ScholarAuthor.id',
                              backref='merged_authors')
    science_direct = db.relationship('ScienceDirectAuthor', backref='merged_authors',
                                     primaryjoin='MergedAuthor.scopus_id == ScienceDirectAuthor.scopus_id')
    semantic_scholar = db.relationship('SemanticScholarAuthor', backref='merged_authors',
                                       primaryjoin='MergedAuthor.semantic_scholar_id == SemanticScholarAuthor.id')


class MergedData(db.Model):
    __tablename__ = 'merged_data'

    id = db.Column(db.ForeignKey('scholar_data.id'), primary_key=True)
    title = db.Column(db.Text, nullable=False)
    abstract = db.Column(db.Text, nullable=False)
    doi = db.Column(db.Text)
    url = db.Column(db.Text, nullable=False)
    pdf_url = db.Column(db.Text, nullable=False)
    publish_date = db.Column(db.DateTime, nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    refreshed_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    citations = db.Column(db.Integer, nullable=False)
    authors = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    keywords = db.Column(db.ARRAY(db.Text), nullable=False)
    journal = db.Column(db.Text, nullable=True)
    semantic_scholar_id = db.Column(db.ForeignKey('semantic_scholar_data.id'))
    pubmed_id = db.Column(db.ForeignKey('pubmed_data.id'))
    pmc_id = db.Column(db.ForeignKey('pmc_data.id'))
    science_direct_id = db.Column(db.ForeignKey('science_direct_data.id'))
    correspondence = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    payed = db.Column(db.Boolean, nullable=False)

    pmc = db.relationship('PmcData', primaryjoin='MergedData.pmc_id == PmcData.id', backref='merged_data')
    pubmed = db.relationship('PubmedData', primaryjoin='MergedData.pubmed_id == PubmedData.id', backref='merged_data')
    scholar = db.relationship('ScholarData', primaryjoin='MergedData.id == ScholarData.id',
                              backref='merged_data')
    science_direct = db.relationship('ScienceDirectData', backref='merged_data',
                                     primaryjoin='MergedData.science_direct_id == ScienceDirectData.id')
    semantic_scholar = db.relationship('SemanticScholarData', backref='merged_data',
                                       primaryjoin='MergedData.semantic_scholar_id == SemanticScholarData.id')


MergedFigureId = db.Sequence('merged_figures_id_seq', start=1)


class MergedFigure(db.Model):
    __tablename__ = 'merged_figures'

    id = db.Column(db.BigInteger, MergedFigureId, primary_key=True, autoincrement=True)
    title = db.Column(db.Text, nullable=False)
    label = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text, nullable=False)
    url = db.Column(db.Text, nullable=False)
    thumbnail = db.Column(db.Text, nullable=True)
    data_id = db.Column(db.ForeignKey('merged_data.id'), nullable=False)
    source = db.Column(db.Text, nullable=False)
    type = db.Column(db.Text, nullable=True)

    data = db.relationship('MergedData', primaryjoin='MergedFigure.data_id == MergedData.id',
                           backref='merged_figures')


MergedOrganizationId = db.Sequence('merged_organizations_id_seq', start=1)


class MergedOrganization(db.Model):
    __tablename__ = 'merged_organizations'

    id = db.Column(db.BigInteger, MergedOrganizationId, primary_key=True, autoincrement=True)
    raw_text = db.Column(db.Text, nullable=False, index=True)
    variants = db.Column(db.JSON, nullable=False)
    department = db.Column(db.Text, nullable=True)
    organization = db.Column(db.Text, nullable=True)
    city = db.Column(db.Text, nullable=True)
    country = db.Column(db.Text, nullable=True)
    postcode = db.Column(db.Text, nullable=True)
    formatted_address = db.Column(db.Text, nullable=True)


class MergedAuthorAdditionalInfo(db.Model):
    __tablename__ = 'merged_authors_additional_info'

    data_id = db.Column(db.ForeignKey('merged_data.id'), nullable=False, primary_key=True)
    author_id = db.Column(db.ForeignKey('merged_authors.id'), nullable=False, primary_key=True)
    info_type = db.Column(db.Text, nullable=False, primary_key=True)
    info_value = db.Column(db.Text, nullable=False)

    data = db.relationship('MergedData', backref='merged_authors_additional_info',
                           primaryjoin='MergedAuthorAdditionalInfo.data_id == MergedData.id')
    author = db.relationship('MergedAuthor', backref='merged_authors_additional_info',
                             primaryjoin='MergedAuthorAdditionalInfo.author_id == MergedAuthor.id')


class MergedDataAuthorOrganizations(db.Model):
    __tablename__ = 'merged_data_author_organizations'

    data_id = db.Column(db.ForeignKey('merged_data.id'), nullable=False, primary_key=True)
    author_id = db.Column(db.ForeignKey('merged_authors.id'), nullable=False, primary_key=True)
    organization_id = db.Column(db.ForeignKey('merged_organizations.id'), nullable=False, primary_key=True)

    data = db.relationship('MergedData', backref='merged_data_author_organizations',
                           primaryjoin='MergedDataAuthorOrganizations.data_id == MergedData.id')
    author = db.relationship('MergedAuthor', backref='merged_data_author_organizations',
                             primaryjoin='MergedDataAuthorOrganizations.author_id == MergedAuthor.id')
    organization = db.relationship('MergedOrganization', backref='merged_data_author_organizations',
                                   primaryjoin='MergedDataAuthorOrganizations.organization_id == MergedOrganization.id')


PlanId = db.Sequence('plans_id_seq', start=1)


class Plan(db.Model):
    __tablename__ = 'plans'

    id = db.Column(db.BigInteger, PlanId, primary_key=True, autoincrement=True)
    title = db.Column(db.Text, nullable=False)
    products = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Integer, nullable=False)
    discount = db.Column(db.Integer, nullable=False)


ProductId = db.Sequence('products_id_seq', start=1)


class Product(db.Model):
    __tablename__ = 'products'

    id = db.Column(db.Integer, ProductId, primary_key=True, autoincrement=True)
    users_id = db.Column(db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.Text, nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, index=True)
    aliases = db.Column(db.ARRAY(db.Text), nullable=False)
    links = db.Column(db.ARRAY(db.Text), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=True, onupdate=datetime.datetime.utcnow)

    users = db.relationship('User', primaryjoin='Product.users_id == User.id', backref='products')


t_product_results = db.Table(
    'product_results',
    db.Column('products_id', db.ForeignKey('products.id'), nullable=False),
    db.Column('merged_data_id', db.ForeignKey('merged_data.id'), nullable=False),
    db.Column('created_at', db.DateTime, nullable=False, default=datetime.datetime.utcnow),
    db.Column('enabled', db.Boolean, nullable=False, index=True)
)


class ProductsSetting(db.Model):
    __tablename__ = 'products_settings'

    products_id = db.Column(db.ForeignKey('products.id'), primary_key=True, nullable=False)
    end_users_enabled = db.Column(db.Boolean, nullable=False)
    end_users_scientists = db.Column(db.Boolean, nullable=False)
    end_users_organizations = db.Column(db.Boolean, nullable=False)
    references_enabled = db.Column(db.Boolean, nullable=False)
    references_images = db.Column(db.Boolean, nullable=False)
    users_id = db.Column(db.ForeignKey('users.id'), primary_key=True, nullable=False)

    products = db.relationship('Product', primaryjoin='ProductsSetting.products_id == Product.id',
                               backref='products_settings')
    users = db.relationship('User', primaryjoin='ProductsSetting.users_id == User.id', backref='products_settings')


UserId = db.Sequence('users_id_seq', start=1)


class User(db.Model):
    __tablename__ = 'users'
    __table_args__ = (
        db.Index('users_idx_1', 'email', 'password'),
    )

    id = db.Column(db.Integer, UserId, primary_key=True, autoincrement=True)
    company = db.Column(db.Text, nullable=False)
    email = db.Column(db.Text, nullable=False, unique=True)
    password = db.Column(db.Text, nullable=False)
    reset_hash = db.Column(db.Text, index=True)
    email_confirmed_at = db.Column(db.DateTime)
    registered_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    plans_id = db.Column(db.ForeignKey('plans.id'))
    user_discount = db.Column(db.Integer)
    notifications = db.Column(db.Integer, nullable=False)

    plans = db.relationship('Plan', primaryjoin='User.plans_id == Plan.id', backref='users')


class WidgetDesign(User):
    __tablename__ = 'widget_design'

    users_id = db.Column(db.ForeignKey('users.id'), primary_key=True)
    color = db.Column(db.Text, nullable=False)
    headline = db.Column(db.JSON, nullable=False)
    text = db.Column(db.JSON, nullable=False)



@app.route('/')
def welcome():
	return render_template('welcome.html')


#TODO MD5 password
@app.route('/signinRequest', methods=['POST'])
def signin():

	if 'email' in request.data and 'password' in request.data :

		user = User.query.filter_by(email=request.data['email'], password=request.data['password']).first()
		if user is None:
			success = False
			result = None
			error = "No user in database"
		else:
			success = True
			result = { 
				"id": user.id, 
				"company": user.company, 
				"email": user.email, 
				"password": user.password, 
				"reset_hash": user.reset_hash, 
				"email_confirmed_at": user.email_confirmed_at, 
				"registered_at": user.registered_at, 
				"plans_id": user.plans_id, 
				"user_discount": user.user_discount, 
				"notifications": user.notifications
				}
			error = "No error"

	else:	
		success = False
		result = None
		error = "No email or password in request"

	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response

#TODO MD5 password, valid email
@app.route('/registrationRequest', methods=['POST'])
def registration():

	if 'company' in request.data and 'email' in request.data and 'password' in request.data :
		user = User.query.filter_by(email=request.data['email']).first()
		if user is None	:
			
			user = User(company = request.data['company'], email = request.data['email'], password = request.data['password'], notifications = 1)
			db.session.add(user)
			db.session.commit()
			user = User.query.filter_by(email=request.data['email'], password=request.data['password']).first()
			if user is None:
				success = False
				result = None
				error = "No user in database"
			else:
				success = True
				result = { 
					"id": user.id, 
					"company": user.company, 
					"email": user.email, 
					"password": user.password, 
					"reset_hash": user.reset_hash, 
					"email_confirmed_at": user.email_confirmed_at, 
					"registered_at": user.registered_at, 
					"plans_id": user.plans_id, 
					"user_discount": user.user_discount, 
					"notifications": user.notifications
					}
				error = "No error"
		else:
			success = False
			result = None
			error = "User already registered"
	else:	
		success = False
		result = None
		error = "No company or email or password in request"

	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response


#TODO What reset for?
@app.route('/resetPasswordRequest', methods=['POST'])
def resetpassword():

	if 'email' in request.data :
		user = User.query.filter_by(email=request.data['email']).first()
		if user is not None	:

			user.password = "resetted_pass"
			db.session.merge(user)
			db.session.flush()
			db.session.commit()

			success = True
			result = True
			error = "No error"
				
		else:
			success = False
			result = None
			error = "No user in database"
	else:	
		success = False
		result = None
		error = "No email in request"

	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response


#TODO Integer users_id
@app.route('/addProductRequest', methods=['POST'])
def addproduct():

	if 'title' in request.data  and 'users_id' in request.data and 'links' in request.data and 'aliases' in request.data :
		
		user = User.query.get(int(request.data['users_id']))
		pprint(request.data)
		if user is not None :
			product = Product(users_id = request.data['users_id'], title = request.data['title'], links = json.loads(request.data['links']), aliases = json.loads(request.data['aliases']), enabled=True)
			db.session.add(product)
			db.session.commit()
			product = Product.query.get(product.id)
			success = True
			result = { 
					"id": product.id, 
					"users_id": product.users_id, 
					"title": product.title, 
					"enabled": product.enabled, 
					"aliases": product.aliases, 
					"links": product.links, 
					"created_at": product.created_at, 
					"updated_at": product.updated_at
					}
			error = "No error"
				
		else:
			success = False
			result = None
			error = "No user in database"
	else:	
		success = False
		result = None
		error = "No title or links or aliases or users_id in request"
		
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response



@app.route('/editProductRequest', methods=['POST', 'GET'])
def editproduct():

	if 'id' in request.data and 'title' in request.data  and 'users_id' in request.data and 'links' in request.data and 'aliases' in request.data :
		
		user = User.query.get(int(request.data['users_id']))

		if user is not None :

			product = Product.query.get(int(request.data['id'])) 
			if product is not None :
				product.title = request.data['title']
				product.users_id = request.data['users_id']
				product.links = json.loads(request.data['links'])
				product.aliases = json.loads(request.data['aliases'])
				db.session.merge(product)
				
				db.session.flush()
				db.session.commit()

				product = Product.query.get(int(request.data['id'])) 
				success = True
				result = { 
						"id": product.id, 
						"users_id": product.users_id, 
						"title": product.title, 
						"enabled": product.enabled, 
						"aliases": product.aliases, 
						"links": product.links, 
						"created_at": product.created_at, 
						"updated_at": product.updated_at
						}
				error = "No error"
				print product.title
			else:
				success = False
				result = None
				error = "No product in database"
				
		else:
			success = False
			result = None
			error = "No user in database"
	else:	
		success = False
		result = None
		error = "No id or title or links or aliases or users_id in request"
		
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response




@app.route('/deleteProductRequest', methods=['POST'])
def deleteproduct():
	if 'id' in request.data :
		product = Product.query.get(int(request.data['id']))
		if product is not None :
			db.session.delete(product)
			db.session.commit()
			#db.engine.execute("delete from " + models.Product.__tablename__ +" where id="+request.data['id'])

			success = True
			result = True
			error = "No error"
		else :
			success = False
			result = False
			error = "No record in DB"
					
	else:	
		success = False
		result = None
		error = "No id in request"
		
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response



@app.route('/plansRequest', methods=['GET'])
def plans():
	plans = Plan.query.all()
	
	my_list = []
	for val in plans:
		my_list.append([val.id, val.title, val.products, val.price, val.discount])

	
	success = True
	result = my_list
	error = "No error"
		
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response


if __name__ == '__main__':
	app.run('0.0.0.0', '3000')
