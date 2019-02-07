import os
from flask import Flask, request, url_for
from flask_api import FlaskAPI, status, exceptions
from tomograph_db_models import db, models
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.sql import select


app = Flask(__name__)
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy()
db.init_app(app)


@app.route('/')
def hello_world():
	
	#app.app_context().push()
	admin = models.Geoname()
	db.session.add(admin)
	db.session.commit()
	return 'Hello World!'


if __name__ == '__main__':
	app.run('0.0.0.0', '3000')
