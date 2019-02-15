import os
import time, json, hashlib, re
from flask import Flask, request, url_for, jsonify, render_template, json, Response
from flask_api import FlaskAPI, status, exceptions
#from tomograph_db_models import db, models
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.sql import select, update, delete
from sqlalchemy import update, delete
from pprint import pprint
from sqlalchemy.orm.attributes import flag_modified
import datetime
from sqlalchemy.dialects.postgresql import DOUBLE_PRECISION
from pprint import pprint
from functools import wraps
from models import *

app = FlaskAPI(__name__)
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
db.init_app(app)



def check_auth(username, password):
    
    return username == 'admin' and password == 'secret'

def authenticate():
    
    return Response(
    'Could not verify your access level for that URL.\n'
    'You have to login with proper credentials', 401,
    {'WWW-Authenticate': 'Basic realm="Login Required"'})

def requires_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization
        if not auth or not check_auth(auth.username, auth.password):
            return authenticate()
        return f(*args, **kwargs)
    return decorated




@app.route('/')
@requires_auth
def welcome():
	return render_template('welcome.html')


#TODO MD5 password
@app.route('/signinRequest', methods=['POST'])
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
					"notifications": user.notifications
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


@app.route('/registrationRequest', methods=['POST'])
def registration():

	if 'company' in request.data and 'email' in request.data and 'password' in request.data :
		user = User.query.filter_by(email=request.data['email']).first()
		if user is None	:
			if re.match(r"[^@]+@[^@]+\.[^@]+", request.data['email']):

				user = User(company = request.data['company'], email = request.data['email'], password = hashlib.md5(request.data['password']).hexdigest(), notifications = 1)
				db.session.add(user)
				db.session.commit()
			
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
					"notifications": user.notifications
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



@app.route('/resetPasswordRequest', methods=['POST'])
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



@app.route('/addProductRequest', methods=['POST'])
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



@app.route('/editProductRequest', methods=['POST', 'GET'])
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




@app.route('/deleteProductRequest', methods=['POST'])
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



@app.route('/plansRequest', methods=['GET'])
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
