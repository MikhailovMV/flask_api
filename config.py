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
    EMAIL_HEAD = "<div style='background-image: url(https://labratfinder.com/image/bg-menu.svg); height: 121px;'><center><img src='https://labratfinder.com/_nuxt/img/7437cab.svg'/></center></div><br/><div>"
    EMAIL_SUB_TEXT = "<br/><br/><br/><center>LabratFinder, LLC. 29092 Boquet Canyon Rd. Silverado, CA 92676</center></div>"
    IS_ENABLE_ERROR_DESCRIPTION = True
    HTTP_PROTOCOL = "http"
    DOMAIN = os.environ.get('APP_DOMAIN', 'labratfinder.com')
    RUN_IP = os.environ.get('APP_RUN_IP', '0.0.0.0')
    RUN_PORT = os.environ.get('APP_RUN_PORT', 3000)
    ERROR_CODES = {
        "999": "Something unexpected happened, please report to support",
        "101": "User not found",
        "102": "Wrong password",
        "103": "Please enter email and password",
        "104": "User not found",
        "105": "Please confirm email before signing in",
        "106": "No company/email/password in request",
        "107": "Email is not valid",
        "108": "No email in request",
        "109": "No letters allowed, number only",
        "110": "No title/link/alias in request",
        "111": "User not authorised. Please log in again",
        "112": "One or more link not valid",
        "113": "One or more aliases is empty",
        "114": "No product in database",
        "115": "No ID in request",
        "116": "No record in database",
        "117": "No product settings in database",
        "118": "No widget data in database",
        "119": "You have reached the limit of products on your plan. Please upgrade to continue",
        "120": "Empty request, please send again",
        "121": "Key error",
        "122": "No plan selected",
        "201": "Provided email is already registered",
        "202": "Bad email format",
        "203": "Password is weak, please enter new one",
        "301": "User not found, please enter different email",
        "401": "Product not found",
        "402": "Widget is disabled",
        "501": "No stripe token",
        "502": "No plan ID",
        "503": "Bad plan ID",
        "504": "No user ID",
        "505": "Wrong user id",
        "506": "User already has an account",
        "507": "User already granted",
        "508": "Bad widget token",
        "601": "This email is undeliverable",
        "900": "Bad request"
    }
    DEFAULT_WIDGET_COLOR = "#135CE1"
    DEFAULT_WIDGET_HEADLINE = {"font": "Abel", "size": 14, "weight": 3}
    DEFAULT_WIDGET_TEXT = {"font": "Abel", "size": 14, "weight": 1}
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
    IS_CACHE_ENABLED = True
    ELASTIC_SEARCH_HOST = os.environ.get('ELASTIC_SEARCH_HOST', 'es.labratfinder.com:80')
    SCRAPYD = {
        'ENABLED': os.environ.get('SCRAPYD_ENABLED', True),
        'HOST': os.environ.get('SCRAPYD_HOST', 'http://sd.labratfinder.com'),
        'USERNAME': os.environ.get('SCRAPYD_USERNAME', 'labratfinder'),
        'PASSWORD': os.environ.get('SCRAPYD_PASSWORD', '5hareThe!rick'),
        'PROJECT': os.environ.get('SCRAPYD_PROJECT', 'labratfinder'),
        'SPIDER': os.environ.get('SCRAPYD_SPIDER', 'CommonSpider')
    }
    ELASTIC_EMAIL = {
        'API_KEY': os.environ.get('ELASTIC_EMAIL_API_KEY', '4e33dbb2-8479-46c6-9dff-d8c5c769d536'),
        'MAIL_FROM': os.environ.get('ELASTIC_EMAIL_MAIL_FROM', 'no-reply@labratfinder.com'),
    }
    UWSGI_IMPORT = False
    STRIPE = {
        'API_KEY': os.environ.get('STRIPE_API_KEY', 'pk_test_VH7bpiMlBd9pW1gcTfQqdUdq00XJyFPEn0'),
        'API_SECRET': os.environ.get('STRIPE_API_SECRET', 'sk_test_MeVhFVleoiPVz3C8wtoRGIgQ00vmpOU0UL'),
        'WEBHOOK_SECRET': os.environ.get('STRIPE_WEBHOOK_SECRET', 'whsec_1nkLpkD1fAZqX3pGZ4PAyVtBRuMowmRw'),
        'LIVE_MODE': bool(os.environ.get('STRIPE_LIVE_MODE', False))
    }
    BASIC_AUTH_USERNAME = 'api'
    BASIC_AUTH_PASSWORD = 'secret'
    HASHIDS_SALT = os.environ.get('HASHIDS_SALT', 'qfg8Aw)1')
    SCHEDULE_JOBS = True
    AWS_BUCKET = os.environ.get('AWS_BUCKET', 'labratfinder')
    AWS_PUBLIC_URL = os.environ.get('AWS_PUBLIC_URL', 'https://s3-us-west-2.amazonaws.com/labratfinder/')
    SHOW_PROCESSING_PRODUCTS = bool(os.environ.get('SHOW_PROCESSING_PRODUCTS', True))
    PUBLISH_DATE_COND = ''  # "AND md.publish_date IS NOT NULL "
    DEV_EMAILS = ['rassouljb@gmail.com', 'mikhailoff83@gmail.com']
    MIN_EMAIL_MATCH_VALUE = int(os.environ.get('MIN_EMAIL_MATCH_VALUE', 3))
    MIN_CRAWLS_COUNT = int(os.environ.get('MIN_CRAWLS_COUNT', 3))
    GOOD_DELIVERABILITY_VALUE = 10


class ProductionConfig(Config):
    DEBUG = False
    DEVELOPMENT = False


class StagingConfig(Config):
    DEVELOPMENT = True
    DEBUG = True
    UWSGI_IMPORT = True
    HTTP_PROTOCOL = "http"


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
    SCHEDULE_JOBS = False
    IS_CACHE_ENABLED = False


class TestingConfig(Config):
    TESTING = True
