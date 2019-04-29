import logging
from werkzeug.contrib.fixers import ProxyFix
from functions import app
import routes
import scheduler


app.wsgi_app = ProxyFix(app.wsgi_app)
if __name__ == '__main__':
    file_handler = logging.FileHandler("error.log")
    file_handler.setLevel(logging.WARNING)
    app.logger.setLevel(logging.DEBUG)
    app.logger.addHandler(file_handler)
    app.logger.debug('APP IS STARTED')
    app.run(app.config['RUN_IP'], int(app.config['RUN_PORT']), use_reloader=False, debug=app.config['DEBUG'])
