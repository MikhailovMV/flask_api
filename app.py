import os
import time, json, hashlib, re, datetime, jwt, smtplib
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


app = FlaskAPI(__name__)
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
#db = SQLAlchemy(app)
db.init_app(app)
project_secret_key = ""
domain_name = "http://curosio.com"



def auth_token():
	if 'Authorization' in request.cookies:
		jwt_auth = jwt.decode(request.cookies['Authorization'], project_secret_key, algorithm='HS256')

		user = User.query.filter_by(email=jwt_auth['email'], password=hashlib.md5(jwt_auth['password']).hexdigest()).first()
		if user is not None :
			return True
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

				msg = MIMEText()
				msg.set_content("Registration complete! Follow link!<br/>"+domain_name+"/contifirm/"+token)
				msg['Subject'] = 'Registration at labratfinder.com complete! Follow link!'
				msg['From'] = "director@curosio.com"
				msg['To'] = user.email

				# Send the message via our own SMTP server.
				s = smtplib.SMTP('localhost')
				s.send_message(msg)
				s.quit()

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


if __name__ == '__main__':
	app.run('0.0.0.0', '3000')
