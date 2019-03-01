
import os
import time, json, hashlib, re, datetime, jwt, smtplib, csv, ssl, logging, logging.config, yaml, cgi
from flask import Flask, request, url_for, jsonify, render_template, json, Response, make_response
from flask_api import FlaskAPI, status, exceptions
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.sql import select, update, delete
from sqlalchemy import update, delete
from pprint import pprint
from sqlalchemy.orm.attributes import flag_modified
from functools import wraps
from tomograph_db_models.models import *
from email.mime.text import MIMEText
from werkzeug.contrib.fixers import ProxyFix
from logging import *
import smtplib as smtp
from dotenv import load_dotenv, find_dotenv  


load_dotenv(dotenv_path="./.env")
load_dotenv(find_dotenv())

app = FlaskAPI(__name__)
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL')
app.config['DEBUG'] = os.environ.get('APP_DEBUG')
app.config['TESTING'] = os.environ.get('APP_TESTING')
app.config['CSRF_ENABLED'] = os.environ.get('APP_CSRF_ENABLED')
app.config['SECRET_KEY'] = os.environ.get('APP_SECRET_KEY')
app.config['DOMAIN']= os.environ.get('APP_DOMAIN')
app.config['RUN_IP']= os.environ.get('APP_RUN_IP')
app.config['RUN_PORT']= os.environ.get('APP_RUN_PORT')
app.config['IS_SEND_EMAILS']= os.environ.get('APP_IS_SEND_EMAILS')
app.config['JWT_SECRET_KEY']= os.environ.get('APP_JWT_SECRET_KEY')
app.config['EMAIL_FROM']= os.environ.get('APP_EMAIL_FROM')
app.config['PASSWORD_EMAIL_FROM']= os.environ.get('APP_PASSWORD_EMAIL_FROM')



db.init_app(app)

def parseint(string):
    return int("".join([x for x in string if x.isdigit()]))

def send_mail( dest_email, subject, email_text):
	email = app.config['EMAIL_FROM']
	password = app.config['PASSWORD_EMAIL_FROM']
	message = 'From: {}\nTo: {}\nSubject: {}\n\n{}'.format(email, dest_email, subject, email_text)
	server = smtp.SMTP_SSL('smtp.yandex.com')
	server.set_debuglevel(1)
	server.ehlo(email)
	server.login(email, password)
	server.sendmail(email, dest_email, message)
	server.quit()

def password_encode(password):
	return hashlib.md5(password.encode('utf-8')).hexdigest()

def get_user_by_token(token):
	try: 	
		jwt_auth = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithm='HS256')
		if 'id' in jwt_auth :
			user = User.query.get(jwt_auth['id'])
			return user
	except Exception as e:
		return None

def auth_token():
	user = None
	if request.headers.get('token') is not None:
		user = get_user_by_token(request.headers.get('token'))	
	elif 'token' in request.cookies:
		user = get_user_by_token(request.cookies['token'])	
	elif 'token' in request.data :
		user = get_user_by_token(request.data['token'])	
	return user

def result_response(result, error, token = None):
	if error is None :
		Response = { 
					"success": True, 
					"result": result
					}  
	else :
		Response = { 
					"success": False, 
					"result": result, 
					"error": { "error_code": error,
  								"error_text": app.config['ERROR_CODES'][str(error)],
  							}
					}
	Response = make_response(Response)	
	Response.headers['Access-Control-Allow-Origin'] = '*' 
	if token is not None :
		Response.set_cookie('token', token)
	return Response  	

def get_token_from_data(id, email):
	return jwt.encode({'id': id, 'email': email}, app.config['JWT_SECRET_KEY'], algorithm='HS256').decode('utf-8')

def get_data_from_token(token):
	return jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithm='HS256')

def validate_link(link):
	regex = re.compile(
        r'^(?:http|ftp)s?://' # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|' #domain...
        r'localhost|' #localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})' # ...or ip
        r'(?::\d+)?' # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
	return re.match(regex, link)

def validate_links_array(links_array):
	for val in links_array:
		if not validate_link(val) :
			return False
	return True

def validate_aliases_array(aliases_array):
	for val in aliases_array:
		if val == "" :
			return False
	return True

def verify_on_valid(val, type_var = 0):
	types = { 0 : "string", 1 : "number" }
	if val == "":
		raise Exception("120", "EMPTY_STRING_SENDED")
	if type_var == 1:
		if not val.isnumeric() :
			raise Exception("109", "LITERAL_IN_NUMBER_VALUE")
	return val
