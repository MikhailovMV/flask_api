import json
from datetime import datetime
from itertools import groupby

import stripe
from flask import render_template
import sqlalchemy as sql

from functions import *

stripe.api_key = app.config['STRIPE']['API_SECRET']


@app.route('/')
@basic_auth.required
def welcome():
    return render_template('welcome.html')


@app.route('/confirm_email', methods=['POST'])
@error_processing
def confirm_email():
    result = None
    request_content = request.get_json(silent=True)
    user = User.query.filter_by(id=request_content['id']).first()
    if user:
        user.email_confirmed_at = datetime.datetime.now()
        result = True
        error = None
        db.session.merge(user)
        db.session.flush()
        db.session.commit()
    else:
        error = 104  # NO_USER_IN_DATABASE
    return result_response(result, error)


@app.route('/confirm/<token>', methods=['GET'])
@error_processing
def confirm(token):
    result = None

    user = get_user_by_token(token)
    if user:
        user.email_confirmed_at = datetime.now()
        result = user.email_confirmed_at
        error = None
        db.session.merge(user)
        db.session.flush()
        db.session.commit()
    else:
        error = 104  # NO_USER_IN_DATABASE
    return render_template('confirm.html')


@app.route('/signin', methods=['POST'])
@error_processing
def signin():
    result = None
    token = None
    request_content = request.get_json(silent=True)
    if 'email' in request_content and 'password' in request_content:
        user = User.query.filter_by(email=request_content['email'].lower()).first()
        if user:
            user = User.query.filter_by(email=request_content['email'].lower(),
                                        password=password_encode(request_content['password'])).first()
            if user:
                if user.email_confirmed_at != None:
                    result = format_user_info(user)
                    error = None
                else:
                    error = 105  # EMAIL_NOT_CONFIRMED
            else:
                error = 102  # SIGNIN_PASWORD_NOT_MATCH
        else:
            error = 104  # NO_USER_IN_DATABASE
    else:
        error = 103  # NO_EMAIL_OR_PASSWORD_IN_REQUEST
    return result_response(result, error, token)


@app.route('/registration', methods=['POST'])
@error_processing
def registration():
    result = None
    request_content = request.get_json(silent=True)
    if 'company' in request_content and 'email' in request_content and 'password' in request_content:
        user = User.query.filter_by(email=request_content['email'].lower()).first()
        if user is None:
            if re.match(r"[^@]+@[^@]+\.[^@]+", request_content['email'].lower()):
                if len(request_content['password']) >= 6:
                    user = User(company=verify_on_valid(request_content['company']),
                                email=verify_on_valid(request_content['email'].lower()),
                                password=password_encode(request_content['password']),
                                notifications=1)
                    db.session.add(user)
                    db.session.commit()
                    wd = WidgetDesign(users_id=user.id, color=app.config['DEFAULT_WIDGET_COLOR'],
                                      headline=app.config['DEFAULT_WIDGET_HEADLINE'],
                                      text=app.config['DEFAULT_WIDGET_TEXT'],
                                      content_settings=app.config['DEFAULT_WIDGET_CONTENT_SETTINGS'])
                    db.session.add(wd)
                    db.session.commit()
                    result = format_user_info(user)
                    error = None

                    send_mail(user.email, 
                              "Please confirm registration at Labratfinder.com", 
                              "Congratulation, you are now registered at Labratfinder.com and ready to bring your marketing and sales to the new level! Please confirm your email by clicking the following " + "<a href ='" + app.config['HTTP_PROTOCOL'] + "://" + app.config['DOMAIN'] + "/auth/confirm/" + user.email + "/" + str(user.id) + "'>link</a>"

                              "<br/><br/>Should you have any questions, please contact us using the contact form on our website." 

                              "<br/><br/>Regards, "
                              "<br/>Prof. Miodrag “Mickey” Micic"
                              "<br/>President of Labratfinder, LLC "
                              "<br/>https://labratfinder.com "
                              )
                else:
                    error = 203  # REGISTER_WEAK_PASSWORD
            else:
                error = 107  # EMAIL_NOT_VALID
        else:
            error = 201  # REGISTER_USER_EXISTS
    else:
        error = 106  # NO_COMPANY_OR_EMAIL_OR_PASSWORD_IN_REQUEST

    return result_response(result, error)


@app.route('/reset_password', methods=['POST'])
@error_processing
def resetpassword():
    result = None
    request_content = request.get_json(silent=True)
    if 'email' in request_content:
        user = User.query.filter_by(email=request_content['email'].lower()).first()
        if user:
            user.reset_hash = password_encode(user.password + str(user.id))
            db.session.merge(user)
            db.session.flush()
            db.session.commit()
            result = True
            if (app.config['IS_SEND_EMAILS']):
                send_mail(user.email, "Reset Password!",
                          "Hello, someone (maybe you) requested password reset for your Labratfinder.com account, to reset the passwords please follow the " + "<a href ='" + app.config['HTTP_PROTOCOL'] + "://" + app.config['DOMAIN'] + "/auth/restore_by/" + user.reset_hash +  "'>link</a> "

                          "<br/><br/>If you haven’t requested password reset, please ignore this email. "

                          "<br/><br/>Should you have any questions, please contact us using the contact form on our website. "

                          "<br/><br/>Regards, "
                          "<br/>Labratfinder, LLC team "
                           )

            error = None
        else:
            error = 104  # NO_USER_IN_DATABASE
    else:
        error = 108  # NO_EMAIL_IN_REQUEST
    return result_response(result, error)


@app.route('/reset_password_by_hash/<hash>', methods=['GET', 'POST'])
@error_processing
def reset_password_by_hash(hash):
    result = None
    user = User.query.filter_by(reset_hash=hash).first()
    if user:
        if request.method == 'POST':
            if len(request.data['password']) >= 6:
                user.password = password_encode(request.data['password'])
                result = True
                error = None
                db.session.merge(user)
                db.session.flush()
                db.session.commit()
            else:
                error = 203  # REGISTER_WEAK_PASSWORD
        else:
            return render_template('reset_password.html', hash=hash, http=app.config['HTTP_PROTOCOL'],
                                   domain=app.config['DOMAIN'])
    else:
        error = 104  # NO_USER_IN_DATABASE
    return result_response(result, error)

@app.route('/restore_password_by_hash', methods=['POST'])
@error_processing
def restore_password_by_hash():
    result = None
    request_content = request.get_json(silent=True)
    user = User.query.filter_by(reset_hash=request_content['hash']).first()
    if user:
        if len(request_content['password']) >= 6:
            user.password = password_encode(request_content['password'])
            user.reset_hash = None
            result = format_user_info(user)
            error = None
            db.session.merge(user)
            db.session.flush()
            db.session.commit()
        else:
            error = 203  # REGISTER_WEAK_PASSWORD
    else:
        error = 104  # NO_USER_IN_DATABASE
    return result_response(result, error)

@app.route('/add_product', methods=['POST'])
@error_processing
def addproduct():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    if 'title' in request_content and 'links' in request_content and 'aliases' in request_content:
        if auth_user:
            if validate_aliases_array(request_content['aliases']):
                if auth_user.stripe_subscription_id:
                    plan = get_user_plan(auth_user)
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
                        schedule_crawler_job()
                        error = None
                    else:
                        error = 119  # LIMIT_PRODUCTS_ON_PLAN
                else:
                    error = 122  # NO_PLAN_SELECTED
            else:
                error = 113  # ONE_OR_MORE_ALIASES_IS_EMPTY

        else:
            error = 111  # NO_AUTH
    else:
        error = 110  # NO_TITLE_OR_LINKS_OR_ALIASES_IN_REQUEST

    return result_response(result, error)


@app.route('/edit_product', methods=['POST'])
@error_processing
def editproduct():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    if 'id' in request_content and 'title' in request_content and 'links' in request_content and 'aliases' in request_content:
        if auth_user:
            if validate_aliases_array(request_content['aliases']):
                product = Product.query.filter_by(id=request_content['id'], users_id=auth_user.id,
                                                  status=True).first()
                if product:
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
                    error = 114  # NO_PRODUCT_IN_DATABASE
            else:
                error = 113  # ONE_OR_MORE_ALIASES_IS_EMPTY

        else:
            error = 111  # NO_AUTH
    else:
        error = 110  # NO_TITLE_OR_LINKS_OR_ALIASES_IN_REQUEST
    return result_response(result, error)


@app.route('/delete_product', methods=['POST'])
@error_processing
def deleteproduct():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    if 'id' in request_content:
        product = Product.query.filter_by(id=request_content['id'], users_id=auth_user.id).first()
        if product:
            product.status = False
            db.session.merge(product)
            db.session.flush()
            db.session.commit()
            result = True
            error = None
        else:
            error = 116  # NO_RECORD_IN_DATABASE
    else:
        error = 115  # NO_ID_IN_REQUEST
    return result_response(result, error)


@app.route('/plans', methods=['GET'])
@error_processing
def plans():
    auth_user = get_auth_user()
    if auth_user:
        plans = db.session.query(Plan).filter(Plan.active == True,
                                              Plan.is_dev == app.config['DEVELOPMENT']).all()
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
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/generate_mailing_list', methods=['POST'])
@error_processing
def generate_mailing_list():
    auth_user = get_auth_user()
    result = None
    error = None
    if auth_user:
        request_content = request.get_json(silent=True)
        mailing_list_sort_order = {'1': 'ma.first_name, ma.last_name', '2': 'cited_by', '3': 'date'}
        csv = ""
        product = Product.query.filter_by(id=request_content.get('product_id', None),
                                          users_id=auth_user.id, status=True).first()
        if product:
            query = ("SELECT ma.id, ma.first_name, ma.last_name, ma.email, ma.cited as cited_by,"
                     " MAX(md.publish_date::DATE) as date, "
                     " MIN(gr.formatted_address) as postal_address, "
                     " MIN(CASE WHEN length(mo.department)::boolean THEN concat(mo.department, ', ', mo.organization)"
                     "   ELSE mo.organization END) as addressee,"
                     " MIN(mo.raw_text) as alternative_address"
                     " FROM (SELECT DISTINCT md.id, unnest(md.authors) as aid "
                     "        FROM merged_data AS md"
                     "        LEFT JOIN product_results AS pr ON merged_data_id = id"
                     "        WHERE pr.products_id = {product_id}) as da"
                     " LEFT JOIN merged_data as md ON md.id = da.id "
                     " LEFT JOIN merged_authors AS ma ON ma.id = da.aid"
                     " LEFT JOIN merged_data_author_organizations as mdao ON da.id = mdao.data_id AND da.aid = mdao.author_id"
                     " LEFT JOIN merged_organizations as mo ON mdao.organization_id = mo.id"
                     " LEFT JOIN geocoding_results AS gr ON mo.geocoding_result_id = gr.id" +
                     (" WHERE da.aid IN ({ids})" if request_content['ids'] else '') +
                     " GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited"
                     " ORDER BY {sort} ASC").format(product_id=product.id,
                                                    ids=",".join(str(x) for x in request_content['ids']),
                                                    sort=mailing_list_sort_order[str(request_content['sort'])])
            authors = db.engine.execute(query)
            data = authors.fetchall()

            if request_content['fields']['date']:
                csv = csv + "DATE;"
            if request_content['fields']['name']:
                csv += "NAME;"
            if request_content['fields']['email']:
                csv += "EMAIL;"
            if request_content['fields']['citations']:
                csv += "CITED;"
            if request_content['fields']['mailing_address']:
                csv += '"ADDRESSEE";"ADDRESS GEO CODED";"ADDRESS FROM PUBLICATION";'
            csv += "\r\n"
            for val in data:
                if request_content['fields']['date']:
                    csv += str(val.date) + ";"
                if request_content['fields']['name']:
                    name = "\"" + val.first_name + " " + val.last_name + "\"" + ";"
                    csv = csv + name
                if request_content['fields']['email']:
                    csv += str(val.email) + ";"
                if request_content['fields']['citations']:
                    csv += str(val.cited_by) + ";"
                if request_content['fields']['mailing_address']:
                    csv += '"' + str(val.addressee) + '";'
                if request_content['fields']['mailing_address']:
                    csv += '"' + str(val.postal_address) + '";'
                if request_content['fields']['mailing_address']:
                    csv += '"' + str(val.alternative_address) + '";'
                csv += "\r\n"
            result = csv
        else:
            error = 114  # NO_PRODUCT_IN_DATABASE
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/content_settings', methods=['POST'])
@error_processing
def content_settings():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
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
    if PS:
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
        error = 117  # NO_PRODUCT_SETTINGS_IN_DATABASE
    return result_response(result, error)


@app.route('/settings', methods=['GET'])
@error_processing
def settings():
    auth_user = get_auth_user()
    result = None
    if auth_user:
        plan = get_user_plan(auth_user)
        result = {"plans_id": plan.id if plan else None,
                  "user_discount": auth_user.user_discount,
                  "notification_frequency": auth_user.notifications,
                  "company": auth_user.company}
        error = None
    else:
        error = 117  # NO_PRODUCT_SETTINGS_IN_DATABASE
    return result_response(result, error)


@app.route('/save_settings', methods=['POST'])
@error_processing
def save_settings():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    if auth_user:
        auth_user.company = request_content['company']
        auth_user.notifications = request_content['notification_frequency']
        db.session.commit()
        result = {"company": auth_user.company, "notification_frequency": auth_user.notifications}
        error = None

    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/save_items_per_page', methods=['POST'])
@error_processing
def save_items_per_page():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    if auth_user:
        auth_user.items_per_page = {**(auth_user.items_per_page or {}),
                                    request_content['table']: request_content['value']}
        db.session.commit()
        error = None
        result = True
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/change_password', methods=['POST'])
@error_processing
def change_password():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    if auth_user.password == password_encode(request_content['old_password']):
        auth_user.password = password_encode(request_content['new_password'])
        db.session.commit()
        result = True
        error = None
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/widget_design', methods=['POST'])
@error_processing
def widget_design():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    wd = WidgetDesign.query.filter_by(users_id=auth_user.id).first()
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
    return result_response(result, error)


@app.route('/save_widget_design', methods=['POST'])
@error_processing
def save_widget_design():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    wd = WidgetDesign.query.filter_by(users_id=auth_user.id).first()
    if wd:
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
        error = 118  # NO_USER_WIDGET_IN_DATABASE
    return result_response(result, error)


@app.route('/apply_to_all_widget_design', methods=['POST'])
@error_processing
def apply_to_all_widget_design():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    if auth_user:
        PS_array = ProductsSetting.query.filter_by(users_id=auth_user.id)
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
            db.session.commit()
        wd = WidgetDesign.query.filter_by(users_id=auth_user.id).first()
        if wd:
            wd.color = request_content['color']
            wd.headline = request_content['headline']
            wd.text = request_content['text']
            wd.content_settings = request_content['content']
            db.session.commit()
            result = wd.toDict()
            del result['users_id']
            result['content'] = result['content_settings']
            del result['content_settings']
            error = None
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/products_list', methods=['POST'])
@error_processing
def products_list():
    auth_user = get_auth_user()
    result = None
    if auth_user:
        sort_order = {1: True, 2: False}
        request_content = request.get_json(silent=True)
        request_content['items_per_page'] = 100
        request_content['page'] = 0
        request_content['query'] = (request_content.get('query', '') or '').lower()
        query = "SELECT * FROM " + Product.__tablename__ + "  WHERE  LOWER(title) LIKE '%%" + str(
            request_content['query']) + "%%' AND users_id = " + str(
            auth_user.id) + " AND status = True  " + " LIMIT " + str(
            str(verify_on_valid(request_content['items_per_page'], 1))) + " OFFSET " + str(
            int(verify_on_valid(request_content['page'], 1)) * int(request_content['items_per_page']))
        data = db.engine.execute(query).fetchall()
        products = []
        if len(data) > 0:
            counts = get_entities_counts([p.id for p in data])

            products_settings = {ps.products_id: ps
                                 for ps in (db.session.query(ProductsSetting)
                                            .filter(ProductsSetting.products_id.in_([p.id for p in data]),
                                                    ProductsSetting.users_id == auth_user.id).all())}
            for product in data:
                product_settings = products_settings.get(product.id, None)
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
                                 },
                                 "status": {
                                     "crawl_started_at": product.crawl_started_at,
                                     "crawl_finished_at": product.crawl_finished_at,
                                     "error": product.error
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
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/switch_product', methods=['POST'])
@error_processing
def switch_product():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    product = Product.query.filter_by(users_id=auth_user.id,
                                      id=int(verify_on_valid(request_content['product_id'], ))).first()
    if product:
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
        error = 114  # NO_PRODUCT_IN_DATABASE
    return result_response(result, error)


@app.route('/product', methods=['POST'])
@error_processing
def product():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    request_content['page'] = 0
    request_content['query'] = request_content.get('query', '').lower()
    if auth_user:
        product = Product.query.filter_by(id=request_content['id'], users_id=auth_user.id).first()
        if product:
            if app.config['IS_CACHE_ENABLED']:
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

                items_per_page = getattr(auth_user, 'items_per_page', {})
                if isinstance(items_per_page, str):
                    items_per_page = json.loads(items_per_page)

                scientists_per_page = int(items_per_page
                                          .get('end_users_scientists',
                                               request.cookies.get('end_users_scientists_rows_per_page',
                                                                   request_content.get('items_per_page', {})
                                                                   .get('scientists', 10))))
                scientists_data = scientists_function(product.id, "cited_by", "DESC",
                                                      scientists_per_page,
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
                    "items_per_page": scientists_per_page,
                    "page": 1
                }}

                organizations_per_page = int(items_per_page
                                             .get('end_users_organizations',
                                                  request.cookies.get('end_users_organizations_rows_per_page',
                                                                      request_content.get('items_per_page', {})
                                                                      .get('organizations', 10))))
                organizations_data = organizations_function(product.id, "scientists_count", "DESC",
                                                            organizations_per_page, request_content['page'])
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
                    "items_per_page": organizations_per_page,
                    "page": 1
                }}

                references_per_page = int(items_per_page
                                          .get('references',
                                               request.cookies.get('references_rows_per_page',
                                                                   request_content.get('items_per_page', {})
                                                                   .get('references', 10))))
                references_data = references_function(product.id, 'date', "DESC", references_per_page,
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
                               'if': val.if_value
                               } for val in references_data],
                    "total": references_count,
                    "items_per_page": references_per_page,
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
                                     },
                                     "status": {
                                         "crawl_started_at": product.crawl_started_at,
                                         "crawl_finished_at": product.crawl_finished_at,
                                         "error": product.error
                                     }
                                     }
                cache.set('product_end_point:' +
                          'product_id:' + str(product.id) +
                          'request_content:' + json.dumps(request_content) +
                          'user_id:' + str(auth_user.id),
                          result,
                          timeout=app.config['CACHE_CONFIG']['CACHE_DEFAULT_TIMEOUT'])
            error = None
        else:
            error = 114  # NO_PRODUCT_IN_DATABASE
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/geofilter_entities', methods=['POST'])
@error_processing
def geofilter_entities():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    error = None
    if auth_user:
        result = get_product_geofilter_entities(request_content['product_id'],
                                                FilterEntityType(int(request_content['entity'])),
                                                request_content['parents'])
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/product_end_users_scientists_list', methods=['POST'])
@error_processing
def product_end_users_scientists_list():
    auth_user = get_auth_user()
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
    if auth_user:
        if app.config['IS_CACHE_ENABLED']:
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
        if app.config['IS_CACHE_ENABLED']:
            cache.set('product_end_users_scientists_list:' +
                      'product_id:' + str(request_content['product_id']) +
                      'request_content:' + json.dumps(request_content) +
                      'user_id:' + str(auth_user.id),
                      result,
                      timeout=app.config['CACHE_CONFIG']['CACHE_DEFAULT_TIMEOUT'])
        error = None
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/product_end_users_organizations_list', methods=['POST'])
@error_processing
def product_end_users_organizations_list():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    request_content['page'] = int(request_content.get('page', 1)) - 1
    sort_field = request_content["sort"].get("field", "scientists_count")
    sort_order_arr = {"1": "ASC", "2": "DESC"}
    sort_order = sort_order_arr[str(request_content["sort"]["order"])]
    request_content['items_per_page'] = request_content.get('items_per_page', 10)
    query = request_content.get('query', '')
    filter_string = request_content.get("filter", None)
    if auth_user:
        if app.config['IS_CACHE_ENABLED']:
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
            if app.config['IS_CACHE_ENABLED']:
                cache.set('product_end_users_organizations_list:' +
                          'product_id:' + str(request_content['product_id']) +
                          'request_content:' + json.dumps(request_content) +
                          'user_id:' + str(auth_user.id),
                          result,
                          timeout=app.config['CACHE_CONFIG']['CACHE_DEFAULT_TIMEOUT'])
        error = None
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/product_references_list', methods=['POST'])
@error_processing
def product_references_list():
    auth_user = get_auth_user()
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
    if auth_user:
        if app.config['IS_CACHE_ENABLED']:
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
                                       'if': val.if_value
                                       })
            page = request_content['page'] + 1
            result = {
                "items": references_arr,
                "total": references_count,
                "items_per_page": int(request_content['items_per_page']),
                "page": page
            }
            if app.config['IS_CACHE_ENABLED']:
                cache.set('product_references_list:' +
                          'product_id:' + str(request_content['product_id']) +
                          'request_content:' + json.dumps(request_content) +
                          'user_id:' + str(auth_user.id),
                          result,
                          timeout=app.config['CACHE_CONFIG']['CACHE_DEFAULT_TIMEOUT'])
        error = None
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/organization_scientists_list', methods=['POST'])
@error_processing
def organization_scientists_list():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    request_content['page'] = int(request_content.get('page', 1)) - 1
    sort = request_content.get('sort')
    sort_field = sort.get('field', 'cited_by')
    sort_order_arr = {"1": "ASC", "2": "DESC"}
    sort_order = sort_order_arr[str(sort.get('order', 2))]
    if auth_user:
        if app.config['IS_CACHE_ENABLED']:
            result = cache.get('organization_scientists_list:' +
                               'product_id:' + str(request_content['product_id']) +
                               'organization_id:' + str(request_content['organization_id']) +
                               'request_content:' + json.dumps(request_content) +
                               'user_id:' + str(auth_user.id)
                               )
            if result is None:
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
                if app.config['IS_CACHE_ENABLED']:
                    cache.set('organization_scientists_list:' +
                              'product_id:' + str(request_content['product_id']) +
                              'organization_id:' + str(request_content['organization_id']) +
                              'request_content:' + json.dumps(request_content) +
                              'user_id:' + str(auth_user.id),
                              result,
                              timeout=app.config['CACHE_CONFIG']['CACHE_DEFAULT_TIMEOUT'])
        error = None
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/switch_product_reference', methods=['POST'])
@error_processing
def switch_product_reference():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    if auth_user:
        product_res = ProductResults.query.filter_by(products_id=verify_on_valid(request_content['product_id'], 1),
                                                     merged_data_id=verify_on_valid(request_content['reference_id'],
                                                                                    1)).first()
        if product_res:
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
            error = 116  # NO_RECORD_IN_DATABASE
    else:
        error = 111  # NO_AUTH

    return result_response(result, error)


@app.route('/widget', methods=['POST'])
@error_processing
def widget():
    result = {}
    request_content = request.get_json(silent=True)
    default_limit = 10

    if not request_content.get('url'):
        raise Exception('401', "PRODUCT_NOT_FOUND")
    target = [i for i in ['references', 'end_users_scientist', 'end_users_organization'] if i in request_content]
    product = db.session.query(Product).filter(Product.links.any(request_content['url'].strip('/'))).first()
    if not product:
        raise Exception('401', "PRODUCT_NOT_FOUND")
    filter_query = request_content.get('query', None)
    es_filter = es_query_filter(filter_query, product.id) if filter_query else None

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
        wd = WidgetDesign.query.filter_by(users_id=product.users_id).first()
        if wd is None:
            wd = WidgetDesign(users_id=product.users_id, color=app.config['DEFAULT_WIDGET_COLOR'],
                              headline=app.config['DEFAULT_WIDGET_HEADLINE'], text=app.config['DEFAULT_WIDGET_TEXT'],
                              content_settings=app.config['DEFAULT_WIDGET_CONTENT_SETTINGS'])
            db.session.add(wd)
            db.session.commit()
        w_res = wd.toDict()
        del w_res['users_id']
        del w_res['content_settings']
        result['widget_design'] = w_res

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
    return result_response(result, error)


@app.route('/fetchuserinfo', methods=['GET'])
@error_processing
def fetchuserinfo():
    result = None
    token = None
    auth_user = get_auth_user()
    if auth_user:
        result = format_user_info(auth_user)
        token = result['token']
        error = None
    else:
        error = 111  # NO_AUTH

    return result_response(result, error, token)


@app.route('/logout', methods=['GET'])
@error_processing
def logout():
    return result_response(True, None, None, True)


@app.route('/contact_us', methods=['POST'])
@error_processing
def contact_us():
    send_mail('an@labratfinder.com', 'New message from labratfinder.com', json.dumps(request.get_json(silent=True)))


@app.route('/subscribe', methods=['POST'])
@error_processing
def subscribe():
    result = False
    error = None
    request_content = request.get_json(silent=True)
    auth_user = get_auth_user()
    stripe_token = request_content.get('stripe_token', None)
    plan_id = request_content.get('plan_id', None)
    customer = None
    if not stripe_token:
        raise Exception('501', "NO_STRIPE_TOKEN")
    if not plan_id:
        raise Exception('502', "NO_PLAN_ID")
    if auth_user.stripe_customer_id:
        customer = stripe.Customer.retrieve(auth_user.stripe_customer_id)
    if not customer:
        customer = stripe.Customer.create(email=auth_user.email)
        auth_user.stripe_customer_id = customer.id
        db.session.commit()
    stripe.Customer.modify(customer.id, source=stripe_token)
    plan = Plan.query.get(plan_id)
    if not plan:
        raise Exception('503', "BAD_PLAN_ID")

    subscription = stripe.Subscription.create(
        customer=customer.id,
        items=[{'plan': plan.stripe_plan_id}]
    )
    if subscription:
        if auth_user.stripe_subscription_id:
            old_subscription = StripeSubscription.query.get(auth_user.stripe_subscription_id)
            if old_subscription.status != StripeSubscriptionStatus.CANCELED.field:
                stripe.Subscription.delete(auth_user.stripe_subscription_id)
        result = {
            "id": plan.id,
            "products": plan.products,
            "title": plan.title,
            "price": plan.price,
            "discount": plan.discount
        }

    return result_response(result, error)


@app.route('/stripe_webhook', methods=['POST'])
@error_processing
def stripe_webhook():
    webhook_secret = app.config['STRIPE'].get("WEBHOOK_SECRET", None)

    payload = request.get_data()
    received_sig = request.headers.get("Stripe-Signature", None)

    try:
        event = stripe.Webhook.construct_event(
            payload, received_sig, webhook_secret
        )
        print(
            "Received event: id={id}, type={type}\n{event}".format(
                id=event.id, type=event.type, event=event
            ))
        if 'customer.subscription' in event.type:
            subscription = event.data.object
            user = db.session.query(User).filter(User.stripe_customer_id == subscription.customer).all()
            if not user:
                print("Bad customer id")
                return "Bad customer id", 400
            user = user[0]
            subscription_obj = StripeSubscription(
                id=subscription.id,
                users_id=user.id,
                customer=subscription.customer,
                created=datetime.datetime.fromtimestamp(subscription.created),
                start=datetime.datetime.fromtimestamp(subscription.start),
                current_period_start=datetime.datetime.fromtimestamp(subscription.current_period_start),
                current_period_end=datetime.datetime.fromtimestamp(subscription.current_period_end),
                status=subscription.status,
                plan_id=subscription.plan.id,
                ended_at=(datetime.datetime.fromtimestamp(subscription.ended_at)
                          if subscription.ended_at else None),
                canceled_at=(datetime.datetime.fromtimestamp(subscription.canceled_at)
                             if subscription.canceled_at else None)
            )
            if event.type == 'customer.subscription.created':
                db.session.add(subscription_obj)
                db.session.commit()
                if user.stripe_subscription_id != subscription.id:
                    user.stripe_subscription_id = subscription.id
            elif event.type == 'customer.subscription.updated' or event.type == 'customer.subscription.deleted':
                db.session.merge(subscription_obj)
                db.session.commit()
                if event.type == 'customer.subscription.deleted':
                    if user.stripe_subscription_id == subscription.id:
                        user.stripe_subscription_id = None
        elif event.type == 'customer.deleted':
            user = (db.session.query(User)
                    .filter(sql.or_(User.stripe_customer_id == event.data.object.id,
                                    User.email == event.data.object.email))
                    .all())
            if user:
                user[0].stripe_customer_id = None
        db.session.commit()
    except ValueError:
        print("Error while decoding event!")
        db.session.rollback()
        return "Bad payload", 400
    except stripe.error.SignatureVerificationError:
        print("Invalid signature!")
        db.session.rollback()
        return "Bad signature", 400

    return "", 200
