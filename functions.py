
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

def organizations_function_count(product_id):
	query = "SELECT count (*) FROM merged_organizations as mo LEFT JOIN merged_data_author_organizations AS mdao ON mo.id = mdao.organization_id LEFT JOIN merged_authors AS ma  ON  ma.id = mdao.author_id LEFT JOIN merged_data AS md ON mdao.data_id = md.id LEFT JOIN product_results AS pr ON pr.merged_data_id = md.id WHERE pr.products_id =  "+str(product_id)+" GROUP BY mo.id"
	organizations = db.engine.execute(query)
	organizations_data=organizations.fetchall()
	return len(organizations_data)


def organizations_function(product_id, sort_field , sort_order , items_per_page, page):
	query = "SELECT mo.id as id, mo.organization as title, mo.raw_text as address, count(ma.id) as scientists_count FROM merged_organizations as mo LEFT JOIN merged_data_author_organizations AS mdao ON mo.id = mdao.organization_id LEFT JOIN merged_authors AS ma  ON  ma.id = mdao.author_id LEFT JOIN merged_data AS md ON mdao.data_id = md.id LEFT JOIN product_results AS pr ON pr.merged_data_id = md.id WHERE pr.products_id =  "+str(product_id)+" GROUP BY mo.id  ORDER BY "+sort_field+" "+sort_order+" LIMIT " + str(items_per_page)+ " OFFSET " + str(int(page) * int(items_per_page))
	organizations = db.engine.execute(query)
	data=organizations.fetchall()	
	return data







def count_authors_by_product_id(product_id):
    query = "SELECT DISTINCT count(ma.id) as count  FROM merged_authors AS ma LEFT JOIN merged_data_author_organizations as mdao ON ma.id = mdao.author_id  WHERE id IN (SELECT UNNEST(merged_data.authors) FROM merged_data, product_results WHERE merged_data.id = product_results.merged_data_id AND product_results.products_id = "+ str(product_id) +" ) "
    authors = db.engine.execute(query)
    authors_data=authors.fetchall()
    return authors_data[0]['count']



def count_references_by_product_id(product_id):
	query = 'SELECT count(id) as count FROM "merged_data" WHERE id IN (SELECT merged_data_id FROM product_results WHERE products_id = '+ str(product_id) +')'
	references = db.engine.execute(query)
	references_data=references.fetchall()
	return references_data[0]["count"]

def get_array_of_corrs_id(product_id):
	query = "SELECT corrs.corr, corrs.count FROM (SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = "+str(product_id)+" GROUP BY corr) AS corrs GROUP BY corrs.corr, corrs.count" 
	corrs_query = db.engine.execute(query)
	corrs=corrs_query.fetchall()
	corrs_result = {}
	for val in corrs:
		corrs_result[val.corr] = val.count
	return corrs_result

def get_array_of_coauthors_id(product_id):
	query_co = "SELECT  ma.id as maid, count(md.id) AS count FROM merged_data AS md  LEFT JOIN merged_data_author_organizations AS mdao ON md.id = mdao.data_id LEFT JOIN merged_authors AS ma ON ma.id = mdao.author_id WHERE ma.id NOT IN (SELECT UNNEST(md.correspondence)  AS corr FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = "+str(product_id)+") AND ma.id IN( SELECT UNNEST(md.authors)  AS author FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = "+str(product_id)+")  GROUP BY maid"
	co = db.engine.execute(query_co)
	co_arr=co.fetchall()
	co_result = {}
	for val in co_arr:
		co_result[val.maid] = val.count
	return co_result

def return_val_from_array(id, array):
	if id in array:
		return array[id]
	else:
		return 0

sort_order_array = {1 : "ASC", 2 : "DESC"}
sort_order_reverse = {1 : True, 2 : False}
def end_users_scientists_function(product_id, items_per_page = 10, page = 0, sort_field = "cited_by", sort_order = 1):
	if sort_field in {"last_name", "cited_by", "date"}:
		real_sort_field = sort_field
	else :
		real_sort_field = "cited_by"
	query_all = "SELECT DISTINCT ma.id, ma.first_name as first_name, ma.last_name as last_name, ma.email as email, false as is_new, ma.cited as cited_by, MIN(md.created_at) as date FROM merged_authors AS ma LEFT JOIN merged_data AS md ON array[ma.id] <@ md.authors LEFT JOIN product_results as pr ON md.id = pr.merged_data_id WHERE pr.products_id = "+str(product_id)+" GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited ORDER BY " + real_sort_field + " DESC"

	all_scientist = db.engine.execute(query_all)
	all_scientist=all_scientist.fetchall()


	array_of_corrs = get_array_of_corrs_id(product_id)
	array_of_coauthors = get_array_of_coauthors_id(product_id)

	query_organizations = "SELECT DISTINCT ma.id FROM merged_authors AS ma LEFT JOIN merged_data AS md ON array[ma.id] <@ md.authors LEFT JOIN product_results as pr ON md.id = pr.merged_data_id WHERE pr.products_id = "+str(product_id)+" GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited ORDER BY " + real_sort_field + " DESC"

	organizations = db.engine.execute(query_organizations)
	organizations=organizations.fetchall()

	organizations_arr = {}
	for val in organizations:
		organizations_arr[val.maid] = {"moid":  val.moid,
										"postal_address": val.postal_address}

	all_scientists = []
	for val in all_scientist:
		all_scientists.append({'id': val.id,
							'first_name': val.first_name,
							'last_name': val.last_name,	
							'email': val.email,
							'is_new': val.is_new,
							'cited_by': val.cited_by,
							#'postal_address': val.postal_address,
							'date': val.date,
							#'organization_ids': val.organizations_ids,
							'corr_author': return_val_from_array(val.id, array_of_corrs),
							'co_author': return_val_from_array(val.id, array_of_coauthors)
							})
	result = {}

	if sort_field == 'corr_author' :
		all_scientists = sorted( all_scientists, key=lambda k: k['corr_author'], reverse = sort_order_reverse[sort_order])
	elif sort_field == 'co_author' :
		all_scientists = sorted( all_scientists, key=lambda k: k['co_author'], reverse = sort_order_reverse[sort_order])
	#print(all_scientists)


