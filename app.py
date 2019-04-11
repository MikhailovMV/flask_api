import logging

from werkzeug.contrib.fixers import ProxyFix

from functions import app

import routes

app.wsgi_app = ProxyFix(app.wsgi_app)
if __name__ == '__main__':
    app.debug = True
    applogger = app.logger
    file_handler = logging.FileHandler("error.log")
    file_handler.setLevel(logging.DEBUG)
    applogger.setLevel(logging.DEBUG)
    applogger.addHandler(file_handler)
    app.run(app.config['RUN_IP'], int(app.config['RUN_PORT']))
