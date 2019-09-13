# coding: utf-8
from tomograph_db_models import db, DictableModel
import datetime
from sqlalchemy.dialects.postgresql import DOUBLE_PRECISION
from sqlalchemy import inspect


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

    geonameid = db.Column(db.Integer, primary_key=True, autoincrement=False)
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


PostalCodeId = db.Sequence('postal_codes_id_seq', start=1)


class PostalCode(db.Model):
    __tablename__ = 'postal_codes'
    __table_args__ = (
        db.Index('postal_codes_idx_1', 'country', 'place_name'),
    )

    id = db.Column(db.BigInteger, PostalCodeId, primary_key=True, autoincrement=True)
    country = db.Column(db.ForeignKey('countryinfo.iso_alpha2'), nullable=True)
    postal_code = db.Column(db.String(20), nullable=False, index=True)
    place_name = db.Column(db.String(180), nullable=True, index=True)
    admin_name1 = db.Column(db.VARCHAR(100), nullable=True)  # state
    admin_code1 = db.Column(db.VARCHAR(20), nullable=True)
    admin_name2 = db.Column(db.VARCHAR(100), nullable=True)  # county/province
    admin_code2 = db.Column(db.VARCHAR(20), nullable=True)
    admin_name3 = db.Column(db.VARCHAR(100), nullable=True)  # community
    admin_code3 = db.Column(db.VARCHAR(20), nullable=True)
    latitude = db.Column(DOUBLE_PRECISION, nullable=True)  # estimated latitude (wgs84)
    longitude = db.Column(DOUBLE_PRECISION, nullable=True)  # estimated longitude (wgs84)
    accuracy = db.Column(db.Integer, nullable=True)  # accuracy of lat/lng from 1=estimated to 6=centroid

    country_rel = db.relationship('CountryInfo', backref='postal_codes',
                                  primaryjoin='PostalCode.country == CountryInfo.iso_alpha2')


PmcAuthorId = db.Sequence('pmc_authors_id_seq', start=1)


class PmcAuthor(db.Model):
    __tablename__ = 'pmc_authors'

    id = db.Column(db.BigInteger, PmcAuthorId, primary_key=True, autoincrement=True)
    name = db.Column(db.Text, nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    email = db.Column(db.Text)
    phone = db.Column(db.Text)
    fax = db.Column(db.Text)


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

    id = db.Column(db.Text, primary_key=True, autoincrement=False)
    title = db.Column(db.Text, nullable=False)
    journal = db.Column(db.Text, nullable=True)
    abstract = db.Column(db.Text, nullable=True)
    url = db.Column(db.Text, nullable=False)
    doi = db.Column(db.Text, nullable=True)
    publish_date = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    file_urls = db.Column(db.ARRAY(db.TEXT()), nullable=True)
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

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=False)
    journal = db.Column(db.JSON, nullable=False)
    doi = db.Column(db.Text, nullable=True)
    title = db.Column(db.Text, nullable=False)
    abstract = db.Column(db.Text, nullable=True)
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
    short_name = db.Column(db.Text, nullable=True)
    full_name = db.Column(db.Text, nullable=False)
    university = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    email_domain = db.Column(db.Text, nullable=True)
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

    scopus_id = db.Column(db.BigInteger, nullable=False, primary_key=True, autoincrement=False)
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

    id = db.Column(db.Text, primary_key=True, autoincrement=False)
    journal = db.Column(db.JSON, nullable=False)
    ids = db.Column(db.JSON, nullable=False)
    title = db.Column(db.Text, nullable=False)
    abstracts = db.Column(db.JSON, nullable=True)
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

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=False)
    first_name = db.Column(db.Text, nullable=False)
    last_name = db.Column(db.Text, nullable=False)
    middle_names = db.Column(db.ARRAY(db.Text), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_checked = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    last_modified_date = db.Column(db.DateTime, nullable=True)
    h_index = db.Column(db.Numeric(6, 2), nullable=True)
    cited = db.Column(db.Integer, nullable=True)
    influental_citations = db.Column(db.Integer, nullable=True)
    cited_by_year_histogram = db.Column(db.JSON, nullable=True)


class SemanticScholarData(db.Model):
    __tablename__ = 'semantic_scholar_data'

    id = db.Column(db.Text, primary_key=True)
    sources = db.Column(db.ARRAY(db.Text), nullable=True)
    journal = db.Column(db.JSON, nullable=True)
    doi = db.Column(db.Text, nullable=True, unique=True)
    title = db.Column(db.Text, nullable=False)
    abstract = db.Column(db.Text, nullable=True)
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


GeocodingResultsId = db.Sequence('geocoding_results_id_seq', start=1)


class GeocodingResults(db.Model):
    __tablename__ = 'geocoding_results'

    id = db.Column(db.Integer, GeocodingResultsId, primary_key=True, autoincrement=True)
    query = db.Column(db.Text, index=True, nullable=False)
    address_components = db.Column(db.JSON, nullable=False)
    formatted_address = db.Column(db.Text, nullable=False)
    geometry = db.Column(db.JSON, nullable=False)
    place_id = db.Column(db.Text)
    plus_code = db.Column(db.JSON)
    types = db.Column(db.ARRAY(db.Text))
    postal_code = db.Column(db.Text)
    country = db.Column(db.Text)
    city = db.Column(db.Text)
    administrative_area_level_1 = db.Column(db.Text)
    administrative_area_level_2 = db.Column(db.Text)
    administrative_area_level_3 = db.Column(db.Text)
    administrative_area_level_4 = db.Column(db.Text)
    administrative_area_level_5 = db.Column(db.Text)


# --------------------------------------------------------------------------------------
# Для API потребуются следующие модели:
# --------------------------------------------------------------------------------------


MergedAuthorId = db.Sequence('merged_authors_id_seq', start=1)


class MergedAuthor(db.Model, DictableModel):
    __tablename__ = 'merged_authors'

    id = db.Column(db.BigInteger, MergedAuthorId, primary_key=True, autoincrement=True)
    first_name = db.Column(db.Text, nullable=False)
    last_name = db.Column(db.Text, nullable=False)
    cited = db.Column(db.Integer, nullable=False)
    email = db.Column(db.Text, nullable=True)
    email_variants = db.Column(db.JSON, nullable=True)
    fax = db.Column(db.Text, nullable=True)
    phone = db.Column(db.Text, nullable=True)
    dirty_email = db.Column(db.Boolean, nullable=False, default=True)
    email_match_value = db.Column(db.Integer, nullable=True)
    email_check_result = db.Column(db.Integer, nullable=True)
    email_not_found = db.Column(db.DateTime, nullable=True)
    email_set_by_user = db.Column(db.ForeignKey('users.id'), nullable=True, index=True)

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
    title = db.Column(db.Text, nullable=False, index=True)
    abstract = db.Column(db.Text, nullable=True)
    doi = db.Column(db.Text, index=True)
    url = db.Column(db.Text, nullable=False, index=True)
    pdf_url = db.Column(db.Text, nullable=False)
    publish_date = db.Column(db.DateTime, nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    refreshed_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    citations = db.Column(db.Integer, nullable=False)
    authors = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    keywords = db.Column(db.ARRAY(db.Text), nullable=False)
    journal = db.Column(db.Text, nullable=True, index=True)
    journal_lower = db.Column(db.Text, nullable=True, index=True)
    semantic_scholar_id = db.Column(db.ForeignKey('semantic_scholar_data.id'))
    pubmed_id = db.Column(db.ForeignKey('pubmed_data.id'))
    pmc_id = db.Column(db.ForeignKey('pmc_data.id'))
    science_direct_id = db.Column(db.ForeignKey('science_direct_data.id'))
    correspondence = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    payed = db.Column(db.Boolean, nullable=False)
    files = db.Column(db.JSON, nullable=True)
    indexed = db.Column(db.Boolean, default=False, index=True)

    table_args__ = (db.Index('ix_merged_data_authors', authors, postgresql_using='gin'),)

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

    table_args__ = (db.Index('ix_merged_figures_data_id', data_id))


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

    geocoded = db.Column(db.Boolean, nullable=False, default=False, server_default='False')
    geocoding_result_id = db.Column(db.ForeignKey('geocoding_results.id'), nullable=True)

    geocoding_result = db.relationship('GeocodingResults', backref='merged_organizations',
                                       primaryjoin='MergedOrganization.geocoding_result_id == GeocodingResults.id')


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
    __table_args__ = (
        db.Index('ix-plans-active-is_dev', 'active', 'is_dev'),
    )

    id = db.Column(db.BigInteger, PlanId, primary_key=True, autoincrement=True)
    title = db.Column(db.Text, nullable=False)
    products = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Integer, nullable=False)
    discount = db.Column(db.Integer, nullable=False)
    stripe_product_id = db.Column(db.Text, nullable=True)
    stripe_plan_id = db.Column(db.Text, nullable=True, unique=True)
    active = db.Column(db.Boolean, nullable=False, server_default='true')
    is_dev = db.Column(db.Boolean, nullable=False, server_default='false')
    is_yearly = db.Column(db.Boolean, nullable=False, server_default='false')


ProductId = db.Sequence('products_id_seq', start=1)


class Product(db.Model, DictableModel):
    __tablename__ = 'products'

    id = db.Column(db.Integer, ProductId, primary_key=True, autoincrement=True)
    users_id = db.Column(db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.Text, nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, index=True)
    aliases = db.Column(db.ARRAY(db.Text), nullable=False)
    links = db.Column(db.ARRAY(db.Text), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=True, onupdate=datetime.datetime.utcnow)
    crawl_started_at = db.Column(db.DateTime, nullable=True, index=True)
    crawl_finished_at = db.Column(db.DateTime, nullable=True, index=True)
    deleted = db.Column(db.Boolean, nullable=False, index=True, server_default='false')
    estimated_references_count = db.Column(db.Integer, nullable=True)
    counts_by_years = db.Column(db.JSON, nullable=True)
    error = db.Column(db.Text, nullable=True)
    is_send_email = db.Column(db.Boolean, nullable=False, server_default='false')
    last_year_parsed = db.Column(db.Integer, nullable=False, server_default='2013')
    last_page_parsed = db.Column(db.Integer, nullable=False, server_default='0')
    processing_finished_at = db.Column(db.DateTime, nullable=True, index=True)
    crawls_count = db.Column(db.Integer, nullable=False, server_default='0')
    last_item_parsed_at = db.Column(db.DateTime, nullable=True, index=True)
    count_end_users = db.Column(db.Integer, nullable=True)
    count_refs = db.Column(db.Integer, nullable=True)
    count_orgs = db.Column(db.Integer, nullable=True)

    users = db.relationship('User', primaryjoin='Product.users_id == User.id', backref='products')

    def toDict(self):
        return {c.key: getattr(self, c.key) for c in inspect(self).mapper.column_attrs}


class ProductResults(db.Model):
    __tablename__ = 'product_results'

    products_id = db.Column(db.ForeignKey('products.id'), nullable=False, primary_key=True, index=True)
    merged_data_id = db.Column(db.ForeignKey('merged_data.id'), nullable=False, primary_key=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    enabled = db.Column(db.Boolean, nullable=False, index=True)
    query_id = db.Column(db.ForeignKey('crawl_meta_info.id'), nullable=True, index=True)


class ProductsSetting(db.Model, DictableModel):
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

    def toDict(self):
        return {c.key: getattr(self, c.key) for c in inspect(self).mapper.column_attrs}


UserId = db.Sequence('users_id_seq', start=1)


class User(db.Model, DictableModel):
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
    user_discount = db.Column(db.Integer)
    notifications = db.Column(db.Integer, nullable=False)
    items_per_page = db.Column(db.JSON, nullable=False, server_default='{}', default='{}')
    stripe_customer_id = db.Column(db.Text, nullable=True, unique=True)
    stripe_subscription_id = db.Column(db.ForeignKey('stripe_subscriptions.id'), nullable=True, unique=True)
    last_login_time =  db.Column(db.DateTime, nullable=True, default=datetime.datetime.utcnow)

    def toDict(self):
        return {c.key: getattr(self, c.key) for c in inspect(self).mapper.column_attrs}


class StripeCheckoutSession(db.Model):
    __tablename__ = 'stripe_checkout_sessions'

    id = db.Column(db.Text, primary_key=True)
    users_id = db.Column(db.ForeignKey('users.id'))
    created = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    status = db.Column(db.Integer, server_default='0')
    changed = db.Column(db.DateTime)
    plan_id = db.Column(db.ForeignKey('plans.stripe_plan_id'))
    subscription_id = db.Column(db.Text, nullable=True)


class StripeSubscription(db.Model):
    __tablename__ = 'stripe_subscriptions'

    id = db.Column(db.Text, primary_key=True)
    users_id = db.Column(db.ForeignKey('users.id'))
    customer = db.Column(db.Text)
    created = db.Column(db.DateTime)
    start = db.Column(db.DateTime)
    current_period_start = db.Column(db.DateTime)
    current_period_end = db.Column(db.DateTime)
    status = db.Column(db.Text)
    canceled_at = db.Column(db.DateTime)
    ended_at = db.Column(db.DateTime)
    plan_id = db.Column(db.ForeignKey('plans.stripe_plan_id'))
    count_products_demo = db.Column(db.Integer, nullable=True)


class WidgetDesign(db.Model, DictableModel):
    __tablename__ = 'widget_design'

    users_id = db.Column(db.ForeignKey('users.id'), primary_key=True)
    color = db.Column(db.Text, nullable=False)
    headline = db.Column(db.JSON, nullable=False)
    text = db.Column(db.JSON, nullable=False)
    content_settings = db.Column(db.JSON, nullable=False)

    def toDict(self):
        return {c.key: getattr(self, c.key) for c in inspect(self).mapper.column_attrs}


class Journals(db.Model, DictableModel):
    __tablename__ = 'journals'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    sourceid = db.Column(db.BigInteger, nullable=False)
    title = db.Column(db.Text, nullable=False, index=True)
    title_lower = db.Column(db.Text, nullable=True, index=True)
    journal_type = db.Column(db.Text, nullable=False)
    issn = db.Column(db.Text, nullable=False)
    if_sjr = db.Column(db.Text, nullable=False)
    sjr_bq = db.Column(db.Text, nullable=False)
    country = db.Column(db.Text, nullable=False)
    publisher = db.Column(db.Text, nullable=False)
    categories = db.Column(db.Text, nullable=False)

    def toDict(self):
        return {c.key: getattr(self, c.key) for c in inspect(self).mapper.column_attrs}


class AggregatesAuthors(db.Model):
    __tablename__ = 'aggregates_authors'
    product_id = db.Column(db.Integer, nullable=False, primary_key=True)
    author_id = db.Column(db.BigInteger, nullable=False, primary_key=True)
    co_author_count = db.Column(db.Integer, nullable=True)
    corr_author_count = db.Column(db.Integer, nullable=True)
    max_publish_date = db.Column(db.DateTime, nullable=True)
    organizations_ids = db.Column(db.ARRAY(db.BIGINT()), nullable=True)
    postal_address = db.Column(db.Text, nullable=True)
    last_organization_id = db.Column(db.BigInteger, nullable=True)
    geocoding_result_id = db.Column(db.BigInteger, nullable=True)


CrawlMetaInfoId = db.Sequence('crawl_meta_info_id_seq', start=1)


class CrawlMetaInfo(db.Model):
    __tablename__ = 'crawl_meta_info'
    __table_args__ = (
        db.Index('crawl_meta_info_idx_1', 'query', 'crawl_index'),
    )

    id = db.Column(db.Integer, CrawlMetaInfoId, primary_key=True, autoincrement=True, unique=True)
    query = db.Column(db.String, nullable=False, unique=True)
    crawl_index = db.Column(db.Integer, nullable=False)
    products_ids = db.Column(db.ARRAY(db.BIGINT()), nullable=False)
    crawl_started_at = db.Column(db.DateTime, nullable=True, index=True)
    crawl_finished_at = db.Column(db.DateTime, nullable=True, index=True)
    estimated_references_count = db.Column(db.Integer, nullable=True)
    counts_by_years = db.Column(db.JSON, nullable=True)
    error = db.Column(db.Text, nullable=True)
    last_year_parsed = db.Column(db.Integer, nullable=False, server_default='2013')
    last_page_parsed = db.Column(db.Integer, nullable=False, server_default='0')
    processing_finished_at = db.Column(db.DateTime, nullable=True, index=True)
    last_item_parsed_at = db.Column(db.DateTime, nullable=True, index=True)


MailingListsGeneratesId = db.Sequence('mailing_lists_generates_id_seq', start=1)


class MailingListsGenerates(db.Model):
    __tablename__ = 'mailing_lists_generates'

    filename = db.Column(db.String, primary_key=True)
    users_id = db.Column(db.ForeignKey('users.id'), index=True)
    products_id = db.Column(db.ForeignKey('products.id'))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    items_count = db.Column(db.Integer)
    ids = db.Column(db.ARRAY(db.Integer()))
    fields = db.Column(db.JSON)
    sort = db.Column(db.Integer)
    filter = db.Column(db.JSON)
    query = db.Column(db.String)
    is_all = db.Column(db.Boolean, server_default='false', default=False)
    downloaded_at = db.Column(db.DateTime)


class GrantAccessUsers(db.Model):
    __tablename__ = 'grant_access_users'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True, unique=True)
    main_user_id = db.Column(db.ForeignKey('users.id'), index=True)
    email = db.Column(db.Text, nullable=False)
    password = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    first_hash = db.Column(db.Text, nullable=False)
    reset_password_at = db.Column(db.DateTime, nullable=True)
    is_deleted = db.Column(db.Boolean, server_default='false', default=False)
    last_login_time =  db.Column(db.DateTime, nullable=True, default=datetime.datetime.utcnow)


class PromoUsers(db.Model):
    __tablename__ = 'promo_users'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True, unique=True)
    email = db.Column(db.Text, nullable=False)
    password = db.Column(db.Text, nullable=False)
    company = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    date_promo_mail = db.Column(db.DateTime, nullable=True)
    date_follow_link = db.Column(db.DateTime, nullable=True)
    count_products = db.Column(db.Integer, nullable=True)
    

class EmailValidation(db.Model, DictableModel):
    __tablename__ = 'email_validations'

    merged_authors_id = db.Column(db.ForeignKey('merged_authors.id'), primary_key=True)
    email = db.Column(db.Text, primary_key=True)
    performed_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    is_validated = db.Column(db.Boolean)
    canonical = db.Column(db.Text)
    mailbox = db.Column(db.Text)
    domain = db.Column(db.Text)
    has_ns = db.Column(db.Boolean, index=True)
    has_mx = db.Column(db.Boolean, index=True)
    has_spf = db.Column(db.Boolean, index=True)
    gibberish = db.Column(db.Float, index=True)
    is_disposable = db.Column(db.Boolean, index=True)
    validity = db.Column(db.Float, index=True)
    deliverability = db.Column(db.Float, index=True)
    error = db.Column(db.Text)


class UsersEmailSuggestions(db.Model, DictableModel):
    __tablename__ = 'users_email_suggestions'

    users_id = db.Column(db.ForeignKey('users.id'), primary_key=True)
    merged_authors_id = db.Column(db.ForeignKey('merged_authors.id'), primary_key=True)
    suggestion = db.Column(db.Text, primary_key=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)