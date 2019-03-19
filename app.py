from functions import *
from werkzeug.contrib.fixers import ProxyFix
from flask import request, render_template, make_response
import logging
from datetime import datetime
from traceback import format_exc
from itertools import groupby


@app.route('/')
def welcome():
    return render_template('welcome.html')


@app.route('/confirm/<token>', methods=['GET'])
def confirm(token):
    result = None
    try:
        user = get_user_by_token(token)
        if user is not None:
            user.email_confirmed_at = datetime.datetime.now()
            result = user.email_confirmed_at
            error = None
            db.session.merge(user)
            db.session.flush()
            db.session.commit()
        else:
            error = 104
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/signin', methods=['POST'])
def signin():
    result = None
    token = None
    request_content = request.get_json(silent=True)
    try:
        if 'email' in request_content and 'password' in request_content:
            user = User.query.filter_by(email=request_content['email']).first()
            if user is not None:
                user = User.query.filter_by(email=request_content['email'],
                                            password=password_encode(request_content['password'])).first()
                if user is not None:
                    if user.email_confirmed_at != None:
                        token = get_token_from_data(user.id, user.email)
                        result = {}
                        result['id'] = user.id
                        result['token'] = token
                        result['email'] = user.email
                        if user.plans_id is not None:
                            plan = Plan.query.get(user.plans_id)
                            if plan is not None:
                                result['plan'] = {
                                    "id": plan.id,
                                    "products": plan.products,
                                    "title": plan.title,
                                    "price": plan.price,
                                    "discount": plan.discount
                                }
                            else:
                                result['plan'] = None
                        else:
                            result['plan'] = None
                        error = None
                    else:
                        error = 105
                else:
                    error = 102
            else:
                error = 104
        else:
            error = 103
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error, token)


@app.route('/registration', methods=['POST'])
def registration():
    result = None
    request_content = request.get_json(silent=True)
    try:
        if 'company' in request_content and 'email' in request_content and 'password' in request_content:
            user = User.query.filter_by(email=request_content['email']).first()
            if user is None:
                if re.match(r"[^@]+@[^@]+\.[^@]+", request_content['email']):
                    if len(request_content['password']) >= 6:
                        user = User(company=verify_on_valid(request_content['company']),
                                    email=verify_on_valid(request_content['email']),
                                    password=password_encode(request_content['password']), notifications=1, plans_id=1)
                        db.session.add(user)
                        db.session.commit()
                        token = get_token_from_data(user.id, user.email)
                        result = {}
                        wd = WidgetDesign(users_id=user.id, color=app.config['DEFAULT_WIDGET_COLOR'],
                                          headline=app.config['DEFAULT_WIDGET_HEADLINE'],
                                          text=app.config['DEFAULT_WIDGET_TEXT'],
                                          content_settings=app.config['DEFAULT_WIDGET_CONTENT_SETTINGS'])
                        db.session.add(wd)
                        db.session.commit()
                        result = {}
                        result['id'] = user.id
                        result['token'] = token
                        result['email'] = user.email
                        if user.plans_id is not None:
                            plan = Plan.query.get(user.plans_id)
                            if plan is not None:
                                result['plan'] = {
                                    "id": plan.id,
                                    "products": plan.products,
                                    "title": plan.title,
                                    "price": plan.price,
                                    "discount": plan.discount
                                }
                            else:
                                result['plan'] = None
                        else:
                            result['plan'] = None
                        error = None
                        if (app.config['IS_SEND_EMAILS']):
                            send_mail(user.email, "Registration confirm!",
                                      "Congratulations!\r\nFor confirm registration please follow " + request.referrer + "confirm/" + token + "")
                    else:
                        error = 203
                else:
                    error = 107
            else:
                error = 201
        else:
            error = 106
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/reset_password', methods=['POST'])
def resetpassword():
    result = None
    request_content = request.get_json(silent=True)
    try:
        if 'email' in request_content:
            user = User.query.filter_by(email=request_content['email']).first()
            if user is not None:
                user.reset_hash = password_encode(user.password + str(user.id))
                db.session.merge(user)
                db.session.flush()
                db.session.commit()
                result = True
                if (app.config['IS_SEND_EMAILS']):
                    send_mail(user.email, "Reset Password!",
                              "Oops!\r\nFor set password please follow " + app.config['HTTP_PROTOCOL'] + "://" +
                              app.config['DOMAIN'] + "/reset_password_by_hash/" + user.reset_hash + "")

                error = None
            else:
                error = 104
        else:
            error = 108
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/reset_password_by_hash/<hash>', methods=['GET', 'POST'])
def reset_password_by_hash(hash):
    result = None
    try:
        user = User.query.filter_by(reset_hash=hash).first()
        if user is not None:
            if request.method == 'POST':
                if len(request.data['password']) >= 6:
                    user.password = password_encode(request.data['password'])
                    result = True
                    error = None
                    db.session.merge(user)
                    db.session.flush()
                    db.session.commit()
                else:
                    error = 203
            else:
                return render_template('reset_password.html', hash=hash, http=app.config['HTTP_PROTOCOL'],
                                       domain=app.config['DOMAIN'])
        else:
            error = 104
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/add_product', methods=['POST'])
def addproduct():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        if 'title' in request_content and 'links' in request_content and 'aliases' in request_content:
            if auth_user is not None:
                if validate_aliases_array(request_content['aliases']):
                    if auth_user.plans_id is not None:
                        plan = Plan.query.get(auth_user.plans_id)
                        count_products = Product.query.filter_by(users_id=auth_user.id, status=True).count()
                        if plan.products > count_products:
                            product = Product(users_id=auth_user.id,
                                              title=verify_on_valid(request_content['title']),
                                              links=request_content['links'],
                                              aliases=request_content['aliases'],
                                              enabled=True,
                                              status=True)
                            db.session.add(product)
                            db.session.commit()
                            product_settings = ProductsSetting(products_id=product.id,
                                                               end_users_enabled=True,
                                                               end_users_scientists=True,
                                                               end_users_organizations=True,
                                                               references_enabled=True,
                                                               references_images=True,
                                                               users_id=auth_user.id)
                            db.session.add(product_settings)
                            db.session.commit()
                            product = Product.query.get(product.id)
                            result = {"id": product.id,
                                      "enabled": product.enabled,
                                      "title": product.title,
                                      "aliases": product.aliases,
                                      "links": product.links,
                                      "scientists": {
                                          "total": 0,
                                          "new": 0
                                      },
                                      "organizations": {
                                          "total": 0,
                                          "new": 0
                                      },
                                      "references": {
                                          "total": 0,
                                          "new": 0
                                      },
                                      "content_setting": {
                                          "end_users_enabled": product_settings.end_users_enabled,
                                          "end_users_options": {
                                              "scientists": product_settings.end_users_scientists,
                                              "organizations": product_settings.end_users_organizations,
                                          },
                                          "references_enabled": product_settings.references_enabled,
                                          "references_options": {
                                              "images": product_settings.references_images,
                                          }
                                      }
                                      }

                            error = None
                        else:
                            error = 119
                    else:
                        error = 122
                else:
                    error = 113

            else:
                error = 111
        else:
            error = 110
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/edit_product', methods=['POST'])
def editproduct():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        if 'id' in request_content and 'title' in request_content and 'links' in request_content and 'aliases' in request_content:
            if auth_user is not None:
                if validate_aliases_array(request_content['aliases']):
                    product = Product.query.filter_by(id=request_content['id'], users_id=auth_user.id,
                                                      status=True).first()
                    if product is not None:
                        product.title = verify_on_valid(request_content['title'])
                        product.links = request_content['links']
                        product.aliases = request_content['aliases']
                        db.session.merge(product)
                        db.session.flush()
                        db.session.commit()
                        product = Product.query.get(int(request_content['id']))
                        product_settings = ProductsSetting.query.filter_by(products_id=product.id,
                                                                           users_id=auth_user.id).first()
                        counts = get_entities_counts([product.id])
                        result = {"id": product.id,
                                  "enabled": product.enabled,
                                  "title": product.title,
                                  "aliases": product.aliases,
                                  "links": product.links,
                                  "scientists": {
                                      "total": counts[product.id].scientists_count,
                                      "new": 0
                                  },
                                  "organizations": {
                                      "total": counts[product.id].organizations_count,
                                      "new": 0
                                  },
                                  "references": {
                                      "total": counts[product.id].references_count,
                                      "new": 0
                                  },
                                  "content_setting": {
                                      "end_users_enabled": product_settings.end_users_enabled,
                                      "end_users_options": {
                                          "scientists": product_settings.end_users_scientists,
                                          "organizations": product_settings.end_users_organizations,
                                      },
                                      "references_enabled": product_settings.references_enabled,
                                      "references_options": {
                                          "images": product_settings.references_images,
                                      }
                                  }
                                  }
                        error = None
                    else:
                        error = 114
                else:
                    error = 113

            else:
                error = 111
        else:
            error = 110
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/delete_product', methods=['POST'])
def deleteproduct():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        if 'id' in request_content:
            product = Product.query.filter_by(id=request_content['id'], users_id=auth_user.id).first()
            if product is not None:
                product.status = False
                db.session.merge(product)
                db.session.flush()
                db.session.commit()
                result = True
                error = None
            else:
                error = 116
        else:
            error = 115
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/plans', methods=['GET'])
def plans():
    auth_user = auth_token()
    if auth_user is not None:
        plans = Plan.query.all()
        plans_array = []
        for plan in plans:
            plans_array.append({
                "id": plan.id,
                "products": plan.products,
                "title": plan.title,
                "price": plan.price,
                "discount": plan.discount,
            })
        else:
            result = plans_array
            error = None
    else:
        result = None
        error = 111
    return result_response(result, error)


@app.route('/generate_mailing_list', methods=['POST'])
def generate_mailing_list():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    mailingListSortOrder = {'1': 'ma.first_name, ma.last_name', '2': 'cited_by', '3': 'date'}
    csv = ""
    error = None
    try:
        query = "SELECT ma.id, ma.first_name as first_name, ma.last_name as last_name, ma.email as email, ma.cited as cited_by, MIN(mo.formatted_address) as postal_address, MIN(md.created_at) as date FROM merged_authors AS ma LEFT JOIN merged_data_author_organizations as mdao ON ma.id = mdao.author_id LEFT JOIN merged_data as md ON md.id =  mdao.data_id LEFT JOIN merged_organizations as mo ON mdao.organization_id = mo.id  WHERE ma.id IN (" + ",".join(
            str(x) for x in request_content[
                'ids']) + ")  GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited, mo.formatted_address ORDER BY " + \
                mailingListSortOrder[str(request_content['sort'])] + " ASC"
        authors = db.engine.execute(query)
        data = authors.fetchall()
        if (request_content['fields']['date'] == True):
            csv = csv + "DATE;"
        if (request_content['fields']['name'] == True):
            csv += "NAME;"
        if (request_content['fields']['email'] == True):
            csv += "EMAIL;"
        if (request_content['fields']['citations'] == True):
            csv += "CITED;"
        if (request_content['fields']['mailing_address'] == True):
            csv += "MAILING_ADDRESS;"
        csv += "\r\n"
        for val in data:
            if (request_content['fields']['date'] == True):
                csv += str(val.date) + ";"
            if (request_content['fields']['name'] == True):
                name = "\"" + val.first_name + " " + val.last_name + "\"" + ";"
                csv = csv + name
            if (request_content['fields']['email'] == True):
                csv += str(val.email) + ";"
            if (request_content['fields']['citations'] == True):
                csv += str(val.cited_by) + ";"
            if (request_content['fields']['mailing_address'] == True):
                csv += str(val.postal_address) + ";"
            csv += "\r\n"
        result = csv
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    if (error is not None):
        Response = make_response(error)
    else:
        Response = make_response(csv)
    Response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    Response.headers['Content-Disposition:'] = 'attachment; filename=mailing_list.csv'
    Response.headers['Pragma'] = 'no-cache'
    return Response


@app.route('/content_settings', methods=['POST'])
def content_settings():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        PS = ProductsSetting.query.filter_by(products_id=int(request_content['product_id']),
                                             users_id=auth_user.id).first()
        if PS is None:
            PS = ProductsSetting(products_id=int(request_content['product_id']),
                                 end_users_enabled=True,
                                 end_users_scientists=True,
                                 end_users_organizations=True,
                                 references_enabled=True,
                                 references_images=True,
                                 users_id=auth_user.id)
            db.session.add(PS)
            db.session.commit()
        if PS is not None:
            if request_content['end_users_enabled'] == True:
                PS.end_users_enabled = True
            else:
                PS.end_users_enabled = False
            if request_content['end_users_options']['scientists'] == True:
                PS.end_users_scientists = True
            else:
                PS.end_users_scientists = False
            if request_content['end_users_options']['organizations'] == True:
                PS.end_users_organizations = True
            else:
                PS.end_users_organizations = False
            if request_content['references_enabled'] == True:
                PS.references_enabled = True
            else:
                PS.references_enabled = False
            if request_content['references_options']['images'] == True:
                PS.references_images = True
            else:
                PS.references_images = False
            db.session.merge(PS)
            db.session.flush()
            db.session.commit()
            result = True
            error = None
        else:
            error = 117
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/settings', methods=['GET'])
def settings():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        if auth_user is not None:

            result = {"plans_id": auth_user.plans_id,
                      "user_discount": auth_user.user_discount,
                      "notification_frequency": auth_user.notifications,
                      "company": auth_user.company}
            error = None
        else:
            error = 117
    except KeyError:
        error = 121
    except Exception as e:
        error = e
    return result_response(result, error)


@app.route('/save_settings', methods=['POST'])
def save_settings():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        user = auth_user
        if auth_user is not None:
            user.company = request_content['company']
            user.notifications = request_content['notification_frequency']
            db.session.merge(user)
            db.session.flush()
            db.session.commit()
            result = {"company": user.company, "notification_frequency": user.notifications}
            error = None

        else:
            error = 111
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/change_password', methods=['POST'])
def change_password():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        user = auth_user
        if user.password == password_encode(request_content['old_password']):
            user.password = password_encode(request_content['new_password'])
            db.session.merge(user)
            db.session.flush()
            db.session.commit()
            result = True
            error = None
        else:
            error = 111
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
    return result_response(result, error)


@app.route('/widget_design', methods=['POST'])
def widget_design():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        wd = WidgetDesign.query.filter_by(users_id=auth_user.id).first()
        # db.session.delete(wd)
        # db.session.commit()
        if wd is None:
            wd = WidgetDesign(users_id=auth_user.id, color=app.config['DEFAULT_WIDGET_COLOR'],
                              headline=app.config['DEFAULT_WIDGET_HEADLINE'], text=app.config['DEFAULT_WIDGET_TEXT'],
                              content_settings=app.config['DEFAULT_WIDGET_CONTENT_SETTINGS'])
            db.session.add(wd)
            db.session.commit()
        result = wd.toDict()
        del result['users_id']
        result['content'] = result['content_settings']
        del result['content_settings']
        error = None
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/save_widget_design', methods=['POST'])
def save_widget_design():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        wd = WidgetDesign.query.filter_by(users_id=auth_user.id).first()
        if wd is not None:
            wd.color = request_content['color']
            wd.headline = request_content['headline']
            wd.text = request_content['text']
            wd.content_settings = request_content['content']
            db.session.merge(wd)
            db.session.flush()
            db.session.commit()
            result = wd.toDict()
            del result['users_id']
            result['content'] = result['content_settings']
            del result['content_settings']
            error = None
        else:
            error = 118
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/apply_to_all_widget_design', methods=['POST'])
def apply_to_all_widget_design():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        user = auth_user
        if user is not None:
            PS_array = ProductsSetting.query.filter_by(users_id=user.id)
            for val in PS_array:
                if request_content['content']['end_users_enabled'] == True:
                    val.end_users_enabled = True
                else:
                    val.end_users_enabled = False
                if request_content['content']['end_users_options']['scientists'] == True:
                    val.end_users_scientists = True
                else:
                    val.end_users_scientists = False
                if request_content['content']['end_users_options']['organizations'] == True:
                    val.end_users_organizations = True
                else:
                    val.end_users_organizations = False
                if request_content['content']['references_enabled'] == True:
                    val.references_enabled = True
                else:
                    val.references_enabled = False
                if request_content['content']['references_options']['images'] == True:
                    val.references_images = True
                else:
                    val.references_images = False
                db.session.merge(val)
                db.session.flush()
                db.session.commit()
            wd = WidgetDesign.query.filter_by(users_id=auth_user.id).first()
            if wd is not None:
                wd.color = request_content['color']
                wd.headline = request_content['headline']
                wd.text = request_content['text']
                wd.content_settings = request_content['content']
                db.session.merge(wd)
                db.session.flush()
                db.session.commit()
                result = wd.toDict()
                del result['users_id']
                result['content'] = result['content_settings']
                del result['content_settings']
                error = None
        else:
            error = 111
    except KeyError:
        error = 121
        app.logger.warn('%s', format_exc())
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
        app.logger.warn('%s', format_exc())
    return result_response(result, error)


@app.route('/products_list', methods=['POST'])
def products_list():
    auth_user = auth_token()
    result = None

    try:
        user = auth_user
        if user is not None:
            sort_order = {1: True, 2: False}
            request_content = request.get_json(silent=True)
            request_content['items_per_page'] = 100
            request_content['page'] = 0
            if 'query' in request_content:
                if request_content['query'] is not None:
                    request_content['query'] = request_content['query'].lower()
                else:
                    request_content['query'] = ""
            else:
                request_content['query'] = ""
            query = "SELECT * FROM " + Product.__tablename__ + "  WHERE  LOWER(title) LIKE '%%" + str(
                request_content['query']) + "%%' AND users_id = " + str(
                user.id) + " AND status = True  " + " LIMIT " + str(
                str(verify_on_valid(request_content['items_per_page'], 1))) + " OFFSET " + str(
                int(verify_on_valid(request_content['page'], 1)) * int(request_content['items_per_page']))
            data = db.engine.execute(query).fetchall()
            products = []
            counts = get_entities_counts([p.id for p in data])
            for product in data:
                product_settings = ProductsSetting.query.filter_by(products_id=product.id, users_id=user.id).first()
                if product_settings is None:
                    product_settings = ProductsSetting(products_id=product.id,
                                                       end_users_enabled=True,
                                                       end_users_scientists=True,
                                                       end_users_organizations=True,
                                                       references_enabled=True,
                                                       references_images=True,
                                                       users_id=auth_user.id)
                    db.session.add(product_settings)
                    db.session.commit()

                products.append({'id': product.id,
                                 'enabled': product.enabled,
                                 'title': product.title,
                                 'aliases': product.aliases,
                                 'links': product.links,
                                 "scientists": {
                                     "total": counts[product.id].scientists_count,
                                     "new": 0
                                 },
                                 "organizations": {
                                     "total": counts[product.id].organizations_count,
                                     "new": 0
                                 },
                                 "references": {
                                     "total": counts[product.id].references_count,
                                     "new": 0
                                 },
                                 "content_setting": {
                                     "end_users_enabled": product_settings.end_users_enabled,
                                     "end_users_options": {
                                         "scientists": product_settings.end_users_scientists,
                                         "organizations": product_settings.end_users_organizations,
                                     },
                                     "references_enabled": product_settings.references_enabled,
                                     "references_options": {
                                         "images": product_settings.references_images,
                                     }
                                 }
                                 })
            if request_content['sort']['field'] == 'title':
                products = sorted(products, key=lambda k: k['title'],
                                  reverse=sort_order[request_content['sort']['order']])
            if request_content['sort']['field'] == 'enabled':
                products = sorted(products, key=lambda k: k["enabled"],
                                  reverse=sort_order[request_content['sort']['order']])
            if request_content['sort']['field'] == 'scientists.total':
                products = sorted(products, key=lambda k: k["scientists"]["total"],
                                  reverse=sort_order[request_content['sort']['order']])
            if request_content['sort']['field'] == 'references.total':
                products = sorted(products, key=lambda k: k["references"]["total"],
                                  reverse=sort_order[request_content['sort']['order']])
            result = products
            error = None
        else:
            error = 111
    except KeyError as e:
        error = 121
        app.logger.warn('%s', format_exc())
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
        app.logger.info('%s', format_exc())
    return result_response(result, error)


@app.route('/switch_product', methods=['POST'])
def switch_product():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    try:
        product = Product.query.filter_by(users_id=auth_user.id,
                                          id=int(verify_on_valid(request_content['product_id'], ))).first()
        if product is not None:
            if product.enabled == True:
                product.enabled = False
            else:
                product.enabled = True
            db.session.merge(product)
            db.session.flush()
            db.session.commit()
            result = product.enabled
            error = None
        else:
            error = 114
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/product', methods=['POST'])
def product():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    request_content['items_per_page'] = 10
    request_content['page'] = 0
    if 'query' in request_content:
        if request_content['query'] is not None:
            request_content['query'] = request_content['query'].lower()
        else:
            request_content['query'] = ""
    else:
        request_content['query'] = ""
    try:
        if auth_user is not None:
            product = Product.query.filter_by(id=request_content['id'], users_id=auth_user.id).first()
            if product is not None:
                result = cache.get('product_end_point:' +
                                   'product_id:' + str(product.id) +
                                   'request_content:' + json.dumps(request_content) +
                                   'user_id:' + str(auth_user.id)
                                   )
                if result is None:
                    product_settings = ProductsSetting.query.filter_by(products_id=product.id,
                                                                       users_id=auth_user.id).first()
                    if product_settings is None:
                        product_settings = ProductsSetting(products_id=product.id,
                                                           end_users_enabled=True,
                                                           end_users_scientists=True,
                                                           end_users_organizations=True,
                                                           references_enabled=True,
                                                           references_images=True,
                                                           users_id=auth_user.id)
                        db.session.add(product_settings)
                        db.session.commit()

                    result = {}

                    countries = get_product_geofilter_entities(product.id, FilterEntityType.COUNTRY)
                    result['end_users_countries'] = countries['items']

                    scientists_data = scientists_function(product.id, "cited_by", "DESC",
                                                          request_content['items_per_page'],
                                                          request_content['page'], request_content['query'])
                    scientist_count = 0
                    if scientists_data:
                        scientist_count = scientists_data[0].full_count
                    result['end_users_scientists'] = {"result": {
                        "items": [{'id': val.id,
                                   'first_name': val.first_name,
                                   'last_name': val.last_name,
                                   'email': val.email,
                                   'is_new': val.is_new,
                                   'cited_by': val.cited_by,
                                   'postal_address': val.postal_address,
                                   'date': val.date,
                                   'organization_ids': val.organizations_ids,
                                   'corr_author': val.corr_author,
                                   'co_author': val.co_author
                                   } for val in scientists_data],
                        "total": scientist_count,
                        "items_per_page": request_content['items_per_page'],
                        "page": 1
                    }}

                    organizations_data = organizations_function(product.id, "scientists_count", "DESC",
                                                                request_content['items_per_page'],
                                                                request_content['page'])
                    organizations_count = 0
                    if organizations_data:
                        organizations_count = organizations_data[0].full_count
                    result['end_users_organizations'] = {"result": {
                        "items": [{'id': val.id,
                                   'title': val.title,
                                   'address': val.address,
                                   'scientists_count': val.scientists_count
                                   } for val in organizations_data],
                        "total": organizations_count,
                        "items_per_page": request_content['items_per_page'],
                        "page": 1
                    }}

                    references_data = references_function(product.id, 'date', "DESC", request_content['items_per_page'],
                                                          request_content['page'], request_content.get('query', None))

                    references_count = 0
                    if references_data:
                        references_count = references_data[0].full_count
                    result['references'] = {"result": {
                        "items": [{'id': val.id,
                                   'citations': val.citations,
                                   'date': val.date,
                                   'title': val.title,
                                   'url': val.url,
                                   'journal': val.journal,
                                   'is_new': val.is_new,
                                   'enabled': val.enabled,
                                   'if': 12.245
                                   } for val in references_data],
                        "total": references_count,
                        "items_per_page": request_content['items_per_page'],
                        "page": 1
                    }}

                    result['product'] = {'id': product.id,
                                         'enabled': product.enabled,
                                         'title': product.title,
                                         'aliases': product.aliases,
                                         'links': product.links,
                                         "scientists": {
                                             "total": scientist_count,
                                             "new": 0
                                         },
                                         "organizations": {
                                             "total": organizations_count,
                                             "new": 0
                                         },
                                         "references": {
                                             "total": references_count,
                                             "new": 0
                                         },
                                         "content_settings": {
                                             "end_users_enabled": product_settings.end_users_enabled,
                                             "end_users_options": {
                                                 "scientists": product_settings.end_users_scientists,
                                                 "organizations": product_settings.end_users_organizations,
                                             },
                                             "references_enabled": product_settings.references_enabled,
                                             "references_options": {
                                                 "images": product_settings.references_images
                                             }
                                         }}
                    cache.set('product_end_point:' +
                              'product_id:' + str(product.id) +
                              'request_content:' + json.dumps(request_content) +
                              'user_id:' + str(auth_user.id),
                              result,
                              timeout=app.config['CACHE_CONFIG']['CACHE_DEFAULT_TIMEOUT'])
                error = None
            else:
                error = 114
        else:
            error = 111
    except KeyError as e:
        error = 121
        app.logger.warn('%s', format_exc())
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
        app.logger.warn('%s', format_exc())
    return result_response(result, error)


@app.route('/geofilter_entities', methods=['POST'])
def geofilter_entities():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    error = None
    try:
        if auth_user is not None:
            result = get_product_geofilter_entities(request_content['product_id'],
                                                    FilterEntityType(int(request_content['entity'])),
                                                    request_content['parents'])
        else:
            error = 111
    except KeyError as e:
        error = 121
        app.logger.warn('%s', format_exc())
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
        app.logger.warn('%s', format_exc())
    return result_response(result, error)


@app.route('/product_end_users_scientists_list', methods=['POST'])
def product_end_users_scientists_list():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)

    request_content['page'] = int(request_content.get('page', 1)) - 1
    request_content['items_per_page'] = request_content.get('items_per_page', 10)

    sort_order_arr = {"1": "ASC", "2": "DESC"}
    if "sort" in request_content:
        if "field" in request_content["sort"]:
            sort_field = request_content["sort"]["field"]
        else:
            sort_field = "cited_by"
        if "order" in request_content["sort"]:
            sort_order = sort_order_arr[str(request_content["sort"]["order"])]
        else:
            sort_order = sort_order_arr["2"]
    else:
        sort_field = "cited_by"
        sort_order = sort_order_arr["2"]

    request_content['query'] = request_content.get('query', "").lower()
    if 'filter' in request_content:
        filter = request_content['filter']
    else:
        filter = None
    try:
        if auth_user is not None:
            result = cache.get('product_end_users_scientists_list:' +
                               'product_id:' + str(request_content['product_id']) +
                               'request_content:' + json.dumps(request_content) +
                               'user_id:' + str(auth_user.id)
                               )

            if result is None:
                scientists_data = scientists_function(request_content['product_id'], sort_field, sort_order,
                                                      request_content['items_per_page'], request_content['page'],
                                                      request_content['query'], filter)
                scientist_count = 0
                if scientists_data:
                    scientist_count = scientists_data[0].full_count

                result = {
                    "items": [{'id': val.id,
                               'first_name': val.first_name,
                               'last_name': val.last_name,
                               'email': val.email,
                               'is_new': val.is_new,
                               'cited_by': val.cited_by,
                               'postal_address': val.postal_address,
                               'date': val.date,
                               'organizations_ids': val.organizations_ids,
                               'corr_author': val.corr_author,
                               'co_author': val.co_author
                               } for val in scientists_data],
                    "total": scientist_count,
                    "items_per_page": int(request_content['items_per_page']),
                    "page": request_content['page'] + 1
                }
            cache.set('product_end_users_scientists_list:' +
                      'product_id:' + str(request_content['product_id']) +
                      'request_content:' + json.dumps(request_content) +
                      'user_id:' + str(auth_user.id),
                      result,
                      timeout=app.config['CACHE_CONFIG']['CACHE_DEFAULT_TIMEOUT'])
            error = None
        else:
            error = 111
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
        app.logger.warn('%s', format_exc())
    return result_response(result, error)


@app.route('/product_end_users_organizations_list', methods=['POST'])
def product_end_users_organizations_list():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    request_content['page'] = int(request_content.get('page', 1)) - 1
    sort_field = request_content["sort"].get("field", "scientists_count")
    sort_order_arr = {"1": "ASC", "2": "DESC"}
    sort_order = sort_order_arr[str(request_content["sort"]["order"])]
    request_content['items_per_page'] = request_content.get('items_per_page', 10)
    query = request_content.get('query', '')
    filter_string = request_content.get("filter", None)
    try:
        if auth_user is not None:
            result = cache.get('product_end_users_organizations_list:' +
                               'product_id:' + str(request_content['product_id']) +
                               'request_content:' + json.dumps(request_content) +
                               'user_id:' + str(auth_user.id)
                               )
            if result is None:
                data = organizations_function(request_content['product_id'], sort_field, sort_order,
                                              request_content['items_per_page'], request_content['page'], query,
                                              filter_string)

                organizations_count = 0
                if data:
                    organizations_count = data[0].full_count
                end_users_organizations = []
                for val in data:
                    end_users_organizations.append({'id': val.id,
                                                    'title': val.title,
                                                    'address': val.address,
                                                    'scientists_count': val.scientists_count
                                                    })
                page = request_content['page'] + 1
                result = {
                    "items": end_users_organizations,
                    "total": organizations_count,
                    "items_per_page": int(request_content['items_per_page']),
                    "page": page
                }
                cache.set('product_end_users_organizations_list:' +
                          'product_id:' + str(request_content['product_id']) +
                          'request_content:' + json.dumps(request_content) +
                          'user_id:' + str(auth_user.id),
                          result,
                          timeout=app.config['CACHE_CONFIG']['CACHE_DEFAULT_TIMEOUT'])
            error = None
        else:
            error = 111
    except KeyError:
        error = 121
        app.logger.warn('%s', format_exc())
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
        app.logger.warn('%s', format_exc())
    return result_response(result, error)


@app.route('/product_references_list', methods=['POST'])
def product_references_list():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    request_content['page'] = int(request_content.get('page', 1)) - 1
    sort = request_content.get('sort')
    sort_field = sort.get("field", "date")
    request_content["sort"]["order"] = sort.get("order", 1)
    sort_order_arr = {"1": "ASC", "2": "DESC"}
    sort_order = sort_order_arr[str(request_content["sort"]["order"])]
    request_content['items_per_page'] = request_content.get('items_per_page', 10)

    request_content['query'] = request_content.get('query', "").lower()
    try:
        if auth_user is not None:
            result = cache.get('product_references_list:' +
                               'product_id:' + str(request_content['product_id']) +
                               'request_content:' + json.dumps(request_content) +
                               'user_id:' + str(auth_user.id)
                               )
            if result is None:

                references_data = references_function(verify_on_valid(request_content['product_id'], 1), sort_field,
                                                      sort_order, request_content['items_per_page'],
                                                      request_content['page'], request_content['query'])
                references_count = 0
                if references_data:
                    references_count = references_data[0].full_count
                references_arr = []

                for val in references_data:
                    references_arr.append({'id': val.id,
                                           'citations': val.citations,
                                           'date': val.date,
                                           'title': val.title,
                                           'url': val.url,
                                           'is_new': val.is_new,
                                           'enabled': val.enabled,
                                           'journal': val.journal,
                                           'if': 12.245
                                           })
                page = request_content['page'] + 1
                result = {
                    "items": references_arr,
                    "total": references_count,
                    "items_per_page": int(request_content['items_per_page']),
                    "page": page
                }
                cache.set('product_references_list:' +
                          'product_id:' + str(request_content['product_id']) +
                          'request_content:' + json.dumps(request_content) +
                          'user_id:' + str(auth_user.id),
                          result,
                          timeout=app.config['CACHE_CONFIG']['CACHE_DEFAULT_TIMEOUT'])
            error = None
        else:
            error = 111
    except KeyError:
        error = 121
        app.logger.warn('%s', format_exc())
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/organization_scientists_list', methods=['POST'])
def organization_scientists_list():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)
    request_content['page'] = int(request_content.get('page', 1)) - 1
    sort = request_content.get('sort')
    sort_field = sort.get('field', 'cited_by')
    sort_order_arr = {"1": "ASC", "2": "DESC"}
    sort_order = sort_order_arr[str(sort.get('order', 2))]
    try:
        if auth_user is not None:

            data = scientists_function(verify_on_valid(request_content['product_id'], 1),
                                       sort_field, sort_order,
                                       request_content.get('items_per_page', 10),
                                       request_content['page'],
                                       filter={
                                           'organization_id': verify_on_valid(request_content['organization_id'], 1)})
            scientist_count = 0
            if data:
                scientist_count = data[0].full_count
            result = {
                "items": [{'id': val.id,
                           'first_name': val.first_name,
                           'last_name': val.last_name,
                           'email': val.email,
                           'is_new': val.is_new,
                           'cited_by': val.cited_by,
                           'postal_address': val.postal_address,
                           'date': val.date,
                           'organizations_ids': val.organizations_ids,
                           'corr_author': val.corr_author,
                           'co_author': val.co_author
                           } for val in data],
                "total": scientist_count,
                "items_per_page": int(request_content.get('items_per_page', '10')),
                "page": request_content['page'] + 1
            }
            error = None
        else:
            error = 111
    except KeyError:
        error = 121
        app.logger.warn('%s', format_exc())
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
        app.logger.warn('%s', format_exc())
    return result_response(result, error)


@app.route('/switch_product_reference', methods=['POST'])
def switch_product_reference():
    auth_user = auth_token()
    result = None
    request_content = request.get_json(silent=True)

    try:
        if auth_user is not None:
            product_res = ProductResults.query.filter_by(products_id=verify_on_valid(request_content['product_id'], 1),
                                                         merged_data_id=verify_on_valid(request_content['reference_id'],
                                                                                        1)).first()
            if product_res is not None:
                if product_res.enabled == True:
                    product_res.enabled = False
                else:
                    product_res.enabled = True
                db.session.merge(product_res)
                db.session.flush()
                db.session.commit()
                result = product_res.enabled
                error = None
            else:
                error = 116
        else:
            error = 111
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error)


@app.route('/widget', methods=['POST'])
def widget():
    result = {}
    request_content = request.get_json(silent=True)
    default_limit = 10
    try:
        if not request_content.get('url'):
            raise Exception('401')
        target = [i for i in ['references', 'end_users_scientist', 'end_users_organization'] if i in request_content]
        product = db.session.query(Product).filter(Product.links.any(request_content['url'].strip('/'))).first()
        if not product:
            raise Exception('401')
        filter_query = request_content.get('query', None)
        es_filter = es_query_filter(filter_query) if filter_query else None

        if not target or len(target) == 3:
            request_content = {
                'references': {
                    'sort': int(WidgetSortReferences(1)),
                    'offset': 0
                },
                'end_users_scientist': {
                    'sort': int(WidgetSortEndUserScientist.CITED_BY),
                    'offset': 0
                },
                'end_users_organization': {
                    'sort': int(WidgetSortEndUserOrganization.NUMBER_OF_SCIENTISTS),
                    'offset': 0
                },
                **request_content,
            }
            product_settings = ProductsSetting.query.filter_by(products_id=product.id).first()
            if product_settings is None:
                product_settings = ProductsSetting(products_id=product.id,
                                                   end_users_enabled=True,
                                                   end_users_scientists=True,
                                                   end_users_organizations=True,
                                                   references_enabled=True,
                                                   references_images=True)
                db.session.add(product_settings)
                db.session.commit()

            counters = get_entities_counts([product.id], es_filter).get(product.id)

            result = {
                'settings': {
                    'end_users_enabled': product_settings.end_users_enabled,
                    'end_users_options': {
                        'scientists': product_settings.end_users_scientists,
                        'organizations': product_settings.end_users_organizations,
                    },
                    'references_enabled': product_settings.references_enabled,
                    'references_options': {
                        'images': product_settings.references_images,
                    }
                },
                'total': {
                    'references': counters.references_count,
                    'scientists': counters.scientists_count,
                    'organizations': counters.organizations_count,
                }
            }

        if 'references' in request_content:
            refs_sort = WidgetSortReferences(int(request_content['references']
                                                 .get('sort', WidgetSortReferences.DATE)))
            refs_offset = int(request_content['references'].get('offset', 0))
            refs_query = (db.session.query(MergedData, ProductResults)
                          .filter(MergedData.id == ProductResults.merged_data_id)
                          .filter(ProductResults.products_id == product.id)
                          .filter(ProductResults.enabled == True)
                          .with_entities(MergedData.id, MergedData.citations, MergedData.publish_date, MergedData.payed,
                                         MergedData.title, MergedData.url, MergedData.journal, MergedData.journal,
                                         func.count(MergedData.id).over().label('total')))
            if es_filter:
                refs_query = refs_query.filter(MergedData.id.in_(es_filter['ids']))
            refs_data = (refs_query
                         .distinct()
                         .order_by(refs_sort.field)
                         .limit(default_limit)
                         .offset(refs_offset).all())
            if refs_data:
                images = {data_id: [i for i in imgs] for data_id, imgs in
                          groupby(db.session.query(MergedFigure)
                                  .filter(MergedFigure.data_id.in_([r.id for r in refs_data]))
                                  .all(), lambda i: i.data_id)}
                result['references'] = {
                    'items': [{'id': val.id,
                               'citations': val.citations,
                               'date': val.publish_date,
                               'title': val.title,
                               'journal': val.journal,
                               'url': val.url,
                               'payed': val.payed,
                               'is_new': False,
                               'images': [{
                                   'id': img.id,
                                   'thumbnail': img.thumbnail,
                                   'url': img.url,
                                   'title': img.title,
                                   'description': img.description
                               } for img in images[val.id]] if val.id in images else []}
                              for val in refs_data],
                    'has_more': refs_offset + default_limit < refs_data[0].total
                }
            else:
                result['references'] = {'items': [], 'has_more': False}

        if 'end_users_scientist' in request_content:
            sci_sort = WidgetSortEndUserScientist(int(request_content['end_users_scientist']
                                                      .get('sort', WidgetSortEndUserScientist.NAME)))
            sci_offset = int(request_content['end_users_scientist'].get('offset', 0))
            sci_query = (db.session.query(MergedAuthor, MergedData, ProductResults)
                         .filter(MergedData.id == ProductResults.merged_data_id)
                         .filter(ProductResults.products_id == product.id)
                         .filter(ProductResults.enabled == True)
                         .filter(MergedData.authors.any(MergedAuthor.id))
                         .with_entities(MergedAuthor.id, MergedAuthor.cited, MergedAuthor.first_name,
                                        MergedAuthor.last_name, func.count(MergedAuthor.id).over().label('total')))

            if es_filter:
                sci_query = sci_query.filter(MergedData.id.in_(es_filter['ids']))

            sci_data = (sci_query
                        .distinct()
                        .order_by(*sci_sort.field)
                        .limit(default_limit)
                        .offset(sci_offset)
                        .all())
            result['end_users_scientist'] = {
                'items': [{'id': val.id,
                           'first_name': val.first_name,
                           'last_name': val.last_name,
                           'cited_by': val.cited,
                           } for val in sci_data],
                'has_more': sci_offset + default_limit < sci_data[0].total
            } if sci_data else {'items': [], 'has_more': False}

        if 'end_users_organization' in request_content:
            org_sort = WidgetSortEndUserOrganization(int(request_content['end_users_organization']
                                                         .get('sort',
                                                              WidgetSortEndUserOrganization.NUMBER_OF_SCIENTISTS)))
            org_offset = int(request_content['end_users_organization'].get('offset', 0))
            org_query = (db.session.query(MergedOrganization, MergedData, ProductResults, MergedDataAuthorOrganizations)
                         .filter(MergedData.id == ProductResults.merged_data_id)
                         .filter(ProductResults.products_id == product.id)
                         .filter(ProductResults.enabled == True)
                         .filter(MergedDataAuthorOrganizations.data_id == MergedData.id)
                         .filter(MergedDataAuthorOrganizations.organization_id == MergedOrganization.id)
                         .with_entities(MergedOrganization.id,
                                        WidgetSortEndUserOrganization.TITLE.field,
                                        WidgetSortEndUserOrganization.NUMBER_OF_SCIENTISTS.field,
                                        func.count(MergedOrganization.id).over().label('total')))

            if es_filter:
                org_query = org_query.filter(MergedData.id.in_(es_filter['ids']))

            org_data = (org_query
                        .distinct()
                        .group_by(MergedOrganization.id)
                        .order_by(getattr(org_sort.field,
                                          'asc' if int(org_sort) == int(WidgetSortEndUserOrganization.TITLE)
                                          else 'desc')())
                        .limit(default_limit)
                        .offset(org_offset)
                        .all())
            result['end_users_organization'] = {
                'items': [{'id': val.id,
                           'title': val.title,
                           'scientists_count': val.scientists_count,
                           } for val in org_data],
                'has_more': org_offset + default_limit < org_data[0].total
            } if org_data else {'items': [], 'has_more': False}

        error = None
    except KeyError:
        error = 121
        app.logger.warn('%s', format_exc())
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
        app.logger.warn('%s', format_exc())
    return result_response(result, error)


@app.route('/fetchuserinfo', methods=['GET'])
def fetchuserinfo():
    result = None
    token = None
    auth_user = auth_token()
    user = auth_user
    try:
        if user is not None:
            token = get_token_from_data(user.id, user.email)
            result = {}
            result['id'] = user.id
            result['token'] = token
            result['email'] = user.email
            if user.plans_id is not None:
                plan = Plan.query.get(user.plans_id)
                if plan is not None:
                    result['plan'] = {
                        "id": plan.id,
                        "products": plan.products,
                        "title": plan.title,
                        "price": plan.price,
                        "discount": plan.discount
                    }
                else:
                    result['plan'] = None
            else:
                result['plan'] = None
            error = None
        else:
            error = 111
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error, token)


@app.route('/logout', methods=['GET'])
def logout():
    result = False
    auth_user = auth_token()
    user = auth_user
    try:
        if user is not None:
            token = get_token_from_data(user.id, user.email)
            result = True
            error = None
        else:
            error = 111
    except KeyError:
        error = 121
    except Exception as e:
        if e in app.config['ERROR_CODES']:
            error = e
        else:
            error = 999
        app.logger.info('%s', e)
    return result_response(result, error, token, True)


app.wsgi_app = ProxyFix(app.wsgi_app)
if __name__ == '__main__':
    app.debug = True
    applogger = app.logger
    file_handler = logging.FileHandler("error.log")
    file_handler.setLevel(logging.DEBUG)
    applogger.setLevel(logging.DEBUG)
    applogger.addHandler(file_handler)
    app.run(app.config['RUN_IP'], int(app.config['RUN_PORT']))
