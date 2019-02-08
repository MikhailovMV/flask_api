import os
from flask import Flask, request, url_for, jsonify, render_template
from flask_api import FlaskAPI, status, exceptions
from tomograph_db_models import db, models
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.sql import select


app = FlaskAPI(__name__)
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy()
db.init_app(app)

#app.app_context().push()
#user = models.User(company = 'YarSU', email = 'mikhail.mikhailov@icloud.com', password = 'mikemike', notifications = 1)
#db.session.add(user)
#db.session.commit()

#export interface Response {
#  success: boolean;
#  result: any;
#  error: responseError
#}

@app.route('/')
def welcome():
	return render_template('welcome.html')

@app.route('/signinRequest')
def signin():



	g = models.User.query.filter_by(email='Tumxuk').first_or_404()
	print g.name
	tasks = [{'1': g.name}]
	#return jsonify(tasks)
	return render_template('welcome.html')









if __name__ == '__main__':
	app.run('0.0.0.0', '3000')
