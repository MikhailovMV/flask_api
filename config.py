import os
basedir = os.path.abspath(os.path.dirname(__file__))

class Config(object):
    DEBUG = False
    TESTING = False
    CSRF_ENABLED = True
    SECRET_KEY = 'sadf34fnhhjkadfvc'
    SQLALCHEMY_DATABASE_URI = 'postgresql://vagrant:vagrant@localhost/tomograph'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = True
    JWT_SECRET_KEY = "ssdfvdsdfvf3sddsfvfvsdv4fnsdfvdshfvdfvsdhjkadfvc"
    EMAIL_FROM = "mikhail.v.mikhailov@yandex.ru"
    PASSWORD_EMAIL_FROM = "mikhailov"
    IS_SEND_EMAILS = False
    IS_ENABLE_ERROR_DESCRIPTION = True
    HTTP_PROTOCOL = "http"
    DOMAIN = "127.0.0.1:8888"
    ERROR_CODES = {
                    "999" : "UNKNOWN_ERROR",
                    "101" : "SIGNIN_USER_NOT_FOUND",
                    "102" : "SIGNIN_PASWORD_NOT_MATCH",
                    "103" : "NO_EMAIL_OR_PASSWORD_IN_REQUEST",
                    "104" : "NO_USER_IN_DATABASE",
                    "105" : "EMAIL_NOT_CONFIRMED",
                    "106" : "NO_COMPANY_OR_EMAIL_OR_PASSWORD_IN_REQUEST",
                    "107" : "EMAIL_NOT_VALID",
                    "108" : "NO_EMAIL_IN_REQUEST",
                    "109" : "LITERAL_IN_NUMBER_VALUE",
                    "110" : "NO_TITLE_OR_LINKS_OR_ALIASES_IN_REQUEST",
                    "111" : "NO_AUTH",
                    "112" : "ONE_OR_MORE_LINKS_NOT_VALID",
                    "113" : "ONE_OR_MORE_ALIASES_IS_EMPTY",
                    "114" : "NO_PRODUCT_IN_DATABASE", 
                    "115" : "No_ID_IN_REQUEST", 
                    "116" : "NO_RECORD_IN_DATABASE", 
                    "117" : "NO_PRODUCT_SETTINGS_IN_DATABASE",
                    "118" : "NO_USER_WIDGET_IN_DATABASE",
                    "119" : "LIMIT_PRODUCTS_ON_PLAN",
                    "120" : "EMPTY_STRING_SENDED",
                    "121" : "NO_KEY_FOR_ONE_OR_MORE_JSON_VALUE_IN_REQUEST",
                    "201" : "REGISTER_USER_EXISTS",
                    "202" : "REGISTER_BAD_EMAIL",
                    "203" : "REGISTER_WEAK_PASSWORD",
                    "301" : "RESET_PASSWORD_EMAIL_NOT_FOUND"
                  }
    DEFAULT_WIDGET_COLOR = "#135CE1"              
    DEFAULT_WIDGET_HEADLINE = {"font-family": "Abel", "font-size": 14, "font-weight": "bold"}
    DEFAULT_WIDGET_TEXT = {"font-family": "Abel", "font-size": 12, "font-weight": "regular"}




class ProductionConfig(Config):
    DEBUG = False

class StagingConfig(Config):
    DEVELOPMENT = True
    DEBUG = True

class DevelopmentConfig(Config):
    DEVELOPMENT = True
    DEBUG = True

class TestingConfig(Config):
    TESTING = True