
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
from flask_cors import CORS
from flask_migrate import Migrate, upgrade

app = FlaskAPI(__name__)
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
CORS(app)
db.init_app(app)

with app.app_context():
    migrate = Migrate(app, db)
    upgrade(directory=os.path.join('.', 'migrations'))


def parseint(string):
    return int("".join([x for x in string if x.isdigit()]))

def send_mail( dest_email, subject, email_text):
	email = app.config['EMAIL_FROM']
	password = app.config['PASSWORD_EMAIL_FROM']
	message = 'From: {}\nTo: {}\nSubject: {}\n\n{}'.format(email, dest_email, subject, email_text)
	server = smtp.SMTP_SSL(app.config['SMTP_SERVER'])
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

def result_response(result, error, token = None, logout = False):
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
	if token is not None and logout == False :
		Response.set_cookie('token', token)
	elif logout == True:
		Response.delete_cookie('token')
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
	return val
	types = { 0 : "string", 1 : "number" }
	if val == "":
		raise Exception("120")
	if type_var == 1:
		if not val.isnumeric() :
			raise Exception("109")
	return val



#===========================SQL=========================

def count_authors_by_product_id(product_id):
    query = "SELECT DISTINCT count(ma.id) as count  FROM merged_authors AS ma LEFT JOIN merged_data_author_organizations as mdao ON ma.id = mdao.author_id  WHERE id IN (SELECT UNNEST(merged_data.authors) FROM merged_data, product_results WHERE merged_data.id = product_results.merged_data_id AND product_results.products_id = "+ str(product_id) +" ) "
    authors = db.engine.execute(query)
    authors_data=authors.fetchall()
    return authors_data[0]['count']

def count_organizations_by_product_id(product_id):
	query = 'SELECT DISTINCT count(mo.organization) as count FROM "merged_organizations" AS mo LEFT JOIN merged_data_author_organizations as mdao ON mdao.organization_id = mo.id WHERE mo.organization IS NOT NULL AND id IN (SELECT organization_id FROM merged_data_author_organizations WHERE data_id IN (SELECT merged_data_id FROM product_results WHERE products_id = '+ str(product_id) +')) '
	organizations = db.engine.execute(query)
	organizations_data=organizations.fetchall()
	return organizations_data[0]["count"]

def count_references_by_product_id(product_id):
	query = 'SELECT count(id) as count FROM "merged_data" WHERE id IN (SELECT merged_data_id FROM product_results WHERE products_id = '+ str(product_id) +')'
	references = db.engine.execute(query)
	references_data=references.fetchall()
	return references_data[0]["count"]

def get_array_of_corrs_id(product_id):
	query = "SELECT corrs.corr, corrs.count FROM (SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = "+str(product_id)+" GROUP BY corr) AS corrs GROUP BY corrs.corr, corrs.count" 
	corrs = db.engine.execute(query)
	corrs=references.fetchall()
	corrs_result = {}
	for val in corrs:
		corrs_result[val.corr] = val.count
	return corrs_result

def get_array_of_co_id(product_id):
	query_co = "SELECT  ma.id as maid, count(md.id) AS count FROM merged_data AS md  LEFT JOIN merged_data_author_organizations AS mdao ON md.id = mdao.data_id LEFT JOIN merged_authors AS ma ON ma.id = mdao.author_id WHERE ma.id NOT IN (SELECT UNNEST(md.correspondence)  AS corr FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = "+str(product.id, 1)+") AND ma.id IN( SELECT UNNEST(md.authors)  AS author FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = "+str(product.id)+")  GROUP BY maid"
	co = db.engine.execute(query_co)
	co_arr=co.fetchall()
	co_result = {}
	for val in corrs:
		co_result[val.maid] = val.count
	return co_result

def return_val_from_array(id, array):
	if id in array:
		return array[id]
	else:
		return 0

