import os
import time, json, hashlib, re, datetime, jwt, smtplib, csv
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


app = FlaskAPI(__name__)
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ECHO'] = True
#db = SQLAlchemy(app)
db.init_app(app)
project_secret_key = ""

def auth_token():
	if 'Authorization' in request.cookies:
		jwt_auth = jwt.decode(request.cookies['Authorization'], project_secret_key, algorithm='HS256')

		user = User.query.filter_by(email=jwt_auth['email'], password=hashlib.md5(jwt_auth['password']).hexdigest()).first()

		if user is not None :
			return True
	return False


def auth_token_by(token):	
	jwt_auth = jwt.decode(token, project_secret_key, algorithm='HS256')
	print jwt_auth['email']
	user = User.query.filter_by(email=jwt_auth['email'], password=hashlib.md5(jwt_auth['password']).hexdigest()).first()
	if user is not None :
		return user.id
	return False

@app.route('/')
def welcome():
	return render_template('welcome.html')
	
@app.route('/signin', methods=['POST'])
def signin():
	 
	if 'email' in request.data and 'password' in request.data :
		user = User.query.filter_by(email=request.data['email']).first()
		if user is None:
			success = False
			result = None
			error = "No user in database"
		else :
				
			user = User.query.filter_by(email=request.data['email'], password=hashlib.md5(request.data['password']).hexdigest()).first()
			if user is None:
				success = False
				result = None
				error = "Password incorrect"
			else:
				token = jwt.encode({'email': request.data['email'],
									'password': request.data['password']},
										project_secret_key, algorithm='HS256').decode('utf-8')
				success = True
				result = { 
					"id": user.id, 
					"company": user.company, 
					"email": user.email, 
					"password": user.password, 
					"reset_hash": user.reset_hash, 
					"email_confirmed_at": user.email_confirmed_at, 
					"registered_at": user.registered_at, 
					"plans_id": user.plans_id, 
					"user_discount": user.user_discount, 
					"notifications": user.notifications,
					"token": token
					}
				error = "No error"
				

	else:	
		success = False
		result = None
		error = "No email or password in request"

	
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}
	
	

	return Response


@app.route('/registration', methods=['POST'])
def registration():

	if 'company' in request.data and 'email' in request.data and 'password' in request.data :
		user = User.query.filter_by(email=request.data['email']).first()
		if user is None	:
			if re.match(r"[^@]+@[^@]+\.[^@]+", request.data['email']):

				user = User(company = request.data['company'], email = request.data['email'], password = hashlib.md5(request.data['password']).hexdigest(), notifications = 1)
				db.session.add(user)
				db.session.commit()
				token = jwt.encode({'email': request.data['email'],
									'password': request.data['password']},
										project_secret_key, algorithm='HS256').decode('utf-8')
				success = True
				result = { 
					"id": user.id, 
					"company": user.company, 
					"email": user.email, 
					"password": user.password, 
					"reset_hash": user.reset_hash, 
					"email_confirmed_at": user.email_confirmed_at, 
					"registered_at": user.registered_at, 
					"plans_id": user.plans_id, 
					"user_discount": user.user_discount, 
					"notifications": user.notifications,
					"token": token
					}
				error = "No error"

				

			else :
				success = False
				result = None
				error = "Email Not Valid"
		else:
			success = False
			result = None
			error = "User already registered"
	else:	
		success = False
		result = None
		error = "No company or email or password in request"

	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response



@app.route('/reset_password', methods=['POST'])
def resetpassword():

	if 'email' in request.data :
		user = User.query.filter_by(email=request.data['email']).first()
		if user is not None	:

			user.password = "resetted_pass"
			db.session.merge(user)
			db.session.flush()
			db.session.commit()

			success = True
			result = True
			error = "No error"
				
		else:
			success = False
			result = None
			error = "No user in database"
	else:	
		success = False
		result = None
		error = "No email in request"

	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response



@app.route('/add_product', methods=['POST'])
def addproduct():
	try:

		if 'title' in request.data  and 'users_id' in request.data and 'links' in request.data and 'aliases' in request.data :

			
			user = User.query.get(int(request.data['users_id']))

			if user is not None :
				product = Product(users_id = request.data['users_id'], title = request.data['title'], links = json.loads(request.data['links']), aliases = json.loads(request.data['aliases']), enabled=True)
				db.session.add(product)
				db.session.commit()
				product = Product.query.get(product.id)
				success = True
				result = { 
						"id": product.id, 
						"users_id": product.users_id, 
						"title": product.title, 
						"enabled": product.enabled, 
						"aliases": product.aliases, 
						"links": product.links, 
						"created_at": product.created_at, 
						"updated_at": product.updated_at
						}
				error = "No error"
					
			else:
				success = False
				result = None
				error = "No user in database"
			
		else:	
			success = False
			result = None
			error = "No title or links or aliases or users_id in request"
		
	except Exception as e:
		success = False
		result = None
		error = e.message
				
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response



@app.route('/edit_product', methods=['POST', 'GET'])
def editproduct():
	try:
		if 'id' in request.data and 'title' in request.data  and 'users_id' in request.data and 'links' in request.data and 'aliases' in request.data :
			
			user = User.query.get(int(request.data['users_id']))

			if user is not None :

				product = Product.query.get(int(request.data['id'])) 
				if product is not None :
					product.title = request.data['title']
					product.users_id = request.data['users_id']
					product.links = json.loads(request.data['links'])
					product.aliases = json.loads(request.data['aliases'])
					db.session.merge(product)
					
					db.session.flush()
					db.session.commit()

					product = Product.query.get(int(request.data['id'])) 
					success = True
					result = { 
							"id": product.id, 
							"users_id": product.users_id, 
							"title": product.title, 
							"enabled": product.enabled, 
							"aliases": product.aliases, 
							"links": product.links, 
							"created_at": product.created_at, 
							"updated_at": product.updated_at
							}
					error = "No error"
					print product.title
				else:
					success = False
					result = None
					error = "No product in database"
					
			else:
				success = False
				result = None
				error = "No user in database"
		else:	
			success = False
			result = None
			error = "No id or title or links or aliases or users_id in request"
	
	except Exception as e:
		success = False
		result = None
		error = e.message
			
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response




@app.route('/delete_product', methods=['POST'])
def deleteproduct():
	try:	
		if 'id' in request.data :
			product = Product.query.get(int(request.data['id']))
			if product is not None :
				db.session.delete(product)
				db.session.commit()
				#db.engine.execute("delete from " + models.Product.__tablename__ +" where id="+request.data['id'])

				success = True
				result = True
				error = "No error"
			else :
				success = False
				result = False
				error = "No record in DB"
						
		else:	
			success = False
			result = None
			error = "No id in request"

	except Exception as e:
		success = False
		result = None
		error = e.message
			
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response



@app.route('/plans', methods=['GET'])
def plans():
	plans = Plan.query.all()
	
	my_list = []
	for val in plans:
		my_list.append([val.id, val.title, val.products, val.price, val.discount])

	
	success = True
	result = my_list
	error = "No error"
		
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response


#TODO error with string ids
@app.route('/generate_mailing_list', methods=['POST'])
def generate_mailing_list():

	mailingListSortOrder = {'1': 'ma.first_name, ma.last_name', '2': 'cited_by', '3': 'date'}
	csv = ""
	error = False
	try:	
		query = "SELECT ma.id, ma.first_name, ma.last_name, ma.email, false as is_new, ma.cited as cited_by, 'address loading...' as postal_address, 1545245964 as date, array_agg(mdao.organization_id) as organizations_ids FROM merged_authors AS ma LEFT JOIN merged_data_author_organizations as mdao ON ma.id = mdao.author_id WHERE id IN (SELECT UNNEST(authors) FROM merged_data ) AND ma.id IN ("+",".join(json.loads(request.data['ids']))+") GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited ORDER BY "+ mailingListSortOrder[request.data['mailingListSortOrder']] +" ASC"
		authors = db.engine.execute(query)
		data=authors.fetchall()

		if (request.data['fields[date]'] == 'true'):  
			csv = csv + "DATE;"
		if (request.data['fields[name]'] == 'true'):      
			csv += "NAME;"    
		if (request.data['fields[email]'] == 'true'): 
			csv += "EMAIL;"        
		if (request.data['fields[citations]'] == 'true'):     
			csv += "CITED;"       
		if (request.data['fields[mailing_address]'] == 'true'):  
			csv += "MAILING_ADDRESS;"
		csv += "\r\n"
		
		
		for val in data:
			if (request.data['fields[date]'] == 'true'):  
				csv += str(val['date']) + ";"
			if (request.data['fields[name]'] == 'true'):      
				csv += str(val['first_name'])  +" "+ str(val['last_name'])  +";"    
			if (request.data['fields[email]'] == 'true'): 
				csv += str(val['email'])  + ";"          
			if (request.data['fields[citations]'] == 'true'):     
				csv += str(val['cited_by']) +";"       
			if (request.data['fields[mailing_address]'] == 'true'):  
				csv += str(val['postal_address'])  +";"
			csv += "\r\n"

		print csv	
	except Exception as e:	
		error = e.message

	if (error != False) :
		Response = make_response(error)    								   
	else:
		Response = make_response(csv)   

	Response.headers['Content-Type'] = 'text/csv; charset=utf-8'            
	Response.headers['Content-Disposition:'] = 'attachment; filename=mailing_list.csv'   
	Response.headers['Pragma'] = 'no-cache'   
	return Response





@app.route('/content_settings', methods=['POST'])
def content_settings():
	try:
		jwt_auth = jwt.decode(request.data['token'], project_secret_key, algorithm='HS256')
		print auth_token_by(request.data['token'])

		PS = ProductsSetting.query.filter_by( products_id = int(request.data['product_id']), users_id = auth_token_by(request.data['token'])).first()

		if PS is not None :
			
			if request.data['ContentSettings[end_users_enabled]'] == 'true' :
				PS.end_users_enabled  = True 
			else:
				PS.end_users_enabled  = False
			if request.data['ContentSettings[end_users_options][scientists]'] == 'true' :
				PS.end_users_scientists = True
			else:
				PS.end_users_scientists  = False
			if request.data['ContentSettings[end_users_options][organizations]'] == 'true' :
				PS.end_users_organizations = True
			else:
				PS.end_users_organizations  = False
			if request.data['ContentSettings[references_enabled]'] == 'true' :
				PS.references_enabled = True
			else:
				PS.references_enabled  = False
			if request.data['ContentSettings[references_options][images]'] == 'true' :
				PS.references_images = True
			else:
				PS.references_images  = False
			
			db.session.merge(PS)
			db.session.flush()
			db.session.commit()

			

			success = True
			result = True
			error = "No error"

			
				
		else:
			success = False
			result = None
			error = "No products settings in database"
		
	
	except Exception as e:
		success = False
		result = None
		error = e.message
			
	Response = { 
		"success": success, 
		"result": result, 
		"error": error 
		}

	return Response


app.wsgi_app = ProxyFix(app.wsgi_app)
if __name__ == '__main__':
	app.run("0.0.0.0", 3000)
