import os

basedir = os.path.abspath(os.path.dirname(__file__))


class Config(object):
    DEBUG = os.environ.get('APP_DEBUG', False)
    TESTING = os.environ.get('APP_TESTING', False)
    CSRF_ENABLED = os.environ.get('APP_CSRF_ENABLED', False)
    SECRET_KEY = os.environ.get('APP_SECRET_KEY', 'aadfcvetrythad')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = True
    JWT_SECRET_KEY = os.environ.get('APP_JWT_SECRET_KEY', 'adfjarfjjvjav')
    EMAIL_FROM = os.environ.get('APP_EMAIL_FROM')
    PASSWORD_EMAIL_FROM = os.environ.get('APP_PASSWORD_EMAIL_FROM')
    SMTP_SERVER = os.environ.get('APP_SMTP_SERVER')
    IS_SEND_EMAILS = os.environ.get('APP_IS_SEND_EMAILS', True)
    IS_ENABLE_ERROR_DESCRIPTION = True
    HTTP_PROTOCOL = "http"
    DOMAIN = os.environ.get('APP_DOMAIN', 'api.labratfinder.com')
    RUN_IP = os.environ.get('APP_RUN_IP', '0.0.0.0')
    RUN_PORT = os.environ.get('APP_RUN_PORT', 3000)
    ERROR_CODES = {
        "999": "UNKNOWN_ERROR",
        "101": "SIGNIN_USER_NOT_FOUND",
        "102": "SIGNIN_PASWORD_NOT_MATCH",
        "103": "NO_EMAIL_OR_PASSWORD_IN_REQUEST",
        "104": "NO_USER_IN_DATABASE",
        "105": "EMAIL_NOT_CONFIRMED",
        "106": "NO_COMPANY_OR_EMAIL_OR_PASSWORD_IN_REQUEST",
        "107": "EMAIL_NOT_VALID",
        "108": "NO_EMAIL_IN_REQUEST",
        "109": "LITERAL_IN_NUMBER_VALUE",
        "110": "NO_TITLE_OR_LINKS_OR_ALIASES_IN_REQUEST",
        "111": "NO_AUTH",
        "112": "ONE_OR_MORE_LINKS_NOT_VALID",
        "113": "ONE_OR_MORE_ALIASES_IS_EMPTY",
        "114": "NO_PRODUCT_IN_DATABASE",
        "115": "NO_ID_IN_REQUEST",
        "116": "NO_RECORD_IN_DATABASE",
        "117": "NO_PRODUCT_SETTINGS_IN_DATABASE",
        "118": "NO_USER_WIDGET_IN_DATABASE",
        "119": "LIMIT_PRODUCTS_ON_PLAN",
        "120": "EMPTY_STRING_SENDED",
        "121": "KEY_ERROR",
        "122": "NO_PLAN_SELECTED",
        "201": "REGISTER_USER_EXISTS",
        "202": "REGISTER_BAD_EMAIL",
        "203": "REGISTER_WEAK_PASSWORD",
        "301": "RESET_PASSWORD_EMAIL_NOT_FOUND",
        "401": "PRODUCT_NOT_FOUND",
        "501": "NO_STRIPE_TOKEN",
        "502": "NO_PLAN_ID",
        "503": "BAD_PLAN_ID",
    }
    DEFAULT_WIDGET_COLOR = "#135CE1"
    DEFAULT_WIDGET_HEADLINE = {"font": "Abel", "size": 14, "weight": 3}
    DEFAULT_WIDGET_TEXT = {"font": "Abel", "size": 12, "weight": 1}
    DEFAULT_WIDGET_CONTENT_SETTINGS = {
        "end_users_enabled": True,
        "end_users_options": {
            "scientists": True,
            "organizations": True
        },
        "references_enabled": True,
        "references_options": {
            "images": True
        }
    }
    CACHE_CONFIG = {
        'CACHE_TYPE': 'redis',
        'CACHE_DEFAULT_TIMEOUT': 300,
        'CACHE_REDIS_HOST': os.environ.get('REDIS_HOST', 'localhost'),
        'CACHE_REDIS_PORT': int(os.environ.get('REDIS_PORT', '6379')),
        'CACHE_REDIS_PASSWORD': os.environ.get('REDIS_PASSWORD', ''),
        'CACHE_KEY_PREFIX': 'labratfinder:'
        # 'DB': 0,
        # 'CACHE_REDIS_URL': 'redis://:@localhost:6363/0'
    }
    IS_CACHE_ENABLED = False
    ELASTIC_SEARCH_HOST = os.environ.get('ELASTIC_SEARCH_HOST', 'es.labratfinder.com:80')
    SCRAPYD = {
        'ENABLED': os.environ.get('SCRAPYD_ENABLED', True),
        'HOST': os.environ.get('SCRAPYD_HOST', 'http://sd.labratfinder.com'),
        'USERNAME': os.environ.get('SCRAPYD_USERNAME', 'labratfinder'),
        'PASSWORD': os.environ.get('SCRAPYD_PASSWORD', '5hareThe!rick'),
        'PROJECT': os.environ.get('SCRAPYD_PROJECT', 'labratfinder'),
        'SPIDER': os.environ.get('SCRAPYD_SPIDER', 'CommonSpider')
    }
    ELASTIC_EMAIL_API_KEY = os.environ.get('ELASTIC_EMAIL_API_KEY', '42e93ee6-0287-4f6d-b312-1c70e90c7cf3')
    UWSGI_IMPORT = False
    STRIPE = {
        'API_KEY': os.environ.get('STRIPE_API_KEY', 'pk_test_VH7bpiMlBd9pW1gcTfQqdUdq00XJyFPEn0'),
        'API_SECRET': os.environ.get('STRIPE_API_SECRET', 'sk_test_MeVhFVleoiPVz3C8wtoRGIgQ00vmpOU0UL'),
        'WEBHOOK_SECRET': os.environ.get('STRIPE_WEBHOOK_SECRET', 'whsec_1nkLpkD1fAZqX3pGZ4PAyVtBRuMowmRw')
    }
    BASIC_AUTH_USERNAME = 'api'
    BASIC_AUTH_PASSWORD = 'secret'



class ProductionConfig(Config):
    DEBUG = False
    DEVELOPMENT = False


class StagingConfig(Config):
    DEVELOPMENT = True
    DEBUG = True
    UWSGI_IMPORT = True


class DevelopmentConfig(Config):
    DEVELOPMENT = True
    DEBUG = True
    SCRAPYD = {
        'ENABLED': False,
        'HOST': os.environ.get('SCRAPYD_HOST', 'http://sd.labratfinder.com'),
        'USERNAME': os.environ.get('SCRAPYD_USERNAME', 'labratfinder'),
        'PASSWORD': os.environ.get('SCRAPYD_PASSWORD', '5hareThe!rick'),
        'PROJECT': os.environ.get('SCRAPYD_PROJECT', 'labratfinder'),
        'SPIDER': os.environ.get('SCRAPYD_SPIDER', 'CommonSpider')
    }
    UWSGI_IMPORT = False
    FLASK_DEBUG = True


class TestingConfig(Config):
    TESTING = True
