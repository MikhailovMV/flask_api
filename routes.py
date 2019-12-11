import json
import math
import urllib.request
from datetime import datetime
from itertools import groupby

import boto3
import paramiko
import sqlalchemy as sql
import stripe
from flask import render_template, redirect

from functions import *
from perfectvalidation import PerfectValidationApi

stripe.api_key = app.config['STRIPE']['API_SECRET']


@app.route('/')
@basic_auth.required
def welcome():
    return render_template('welcome.html')


@app.route('/count_links/<id_promo_user>', methods=['GET', 'POST'])
def count_links(id_promo_user):
    promo_user = PromoUsers.query.get(id_promo_user)
    promo_user.date_follow_link = datetime.datetime.now()
    db.session.merge(promo_user)
    db.session.flush()
    db.session.commit()
    return redirect("https://labratfinder.com")


@app.route('/admin_page', methods=['GET', 'POST'])
@basic_auth.required
def admin_page():
    messages = []
    alerts = []

    # Production Server
    host = 'labratfinder.com'
    user = 'ubuntu'
    port = 2255
    key_filename = '/home/ubuntu/labratfinder/.ssh/shrick.pem'
    # key_filename = '/home/vagrant/.ssh/shrick.pem'
    timeout = 60
    try:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(hostname=host, username=user, key_filename=key_filename, port=port, timeout=timeout)
        stdin, stdout, stderr = client.exec_command('df -h /dev/xvda1')
        data_production = stdout.read() + stderr.read()
        stdin, stdout, stderr = client.exec_command('top -b -n 1')
        data_production_ram = stdout.read() + stderr.read()
        client.close()
    except Exception as e:
        print(e)
        data_production = "Not Connected!"
        data_production_ram = ""
    # Additional Server
    host_es = 'es.labratfinder.com'
    user_es = 'ubuntu'
    port_es = 22

    try:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(hostname=host_es, username=user_es, key_filename=key_filename, port=port_es, timeout=timeout)
        stdin, stdout, stderr = client.exec_command('df -h /dev/xvda1')
        data_additional = stdout.read() + stderr.read()

        stdin, stdout, stderr = client.exec_command('top -b -n 1')
        data_additional_ram = stdout.read() + stderr.read()
        client.close()
    except Exception as e:
        print(e)
        data_additional = "Not Connected!"
        data_additional_ram = ""

    try:
        es_data = urllib.request.urlopen("http://es.labratfinder.com").read(1000)
        es_data = json.loads(es_data)
        if es_data.get('cluster_name', '') == "docker-cluster":
            es_data = "ElasticSearch is Up!"
        else:
            es_data = "ElasticSearch is Down!"
    except:
        es_data = "ElasticSearch is Down!"

    try:
        widget_data = urllib.request.urlopen("http://widget.labratfinder.com/labratfinder-widget.min.js").read(1000)
        widget_data = str(widget_data) if widget_data else ''
        print(widget_data)
        if widget_data and widget_data.find('function(e)') != - 1:
            widget_data = "Widget is Up!"
        else:
            widget_data = "Widget is Down!"
    except:
        widget_data = "Widget is Down!"

    ########## Actions
    if request.method == 'POST':
        if 'reboot_es' in request.data:
            try:
                client = paramiko.SSHClient()
                client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                client.connect(hostname=host_es, username=user_es, key_filename=key_filename, port=port_es,
                               timeout=timeout)
                channel = client.invoke_shell()
                stdin = channel.makefile('wb')
                stdout = channel.makefile('rb')

                stdin.write('''
                            cd ~/labratfinder/
                            sudo service nginx stop
                            sudo sysctl -w vm.max_map_count=262144
                            docker-compose restart
                            exit
                ''')
                out = str(stdout.read())
                messages.append(out.replace("\\r\\n", "<br/>").replace("\\n", "<br/>").replace("\\r", "<br/>"))
                print(out)

                stdout.close()
                stdin.close()
                client.close()

            except Exception as e:
                print(e)
                alerts.append(str(e))

        if 'reboot_docker' in request.data:
            try:
                client = paramiko.SSHClient()
                client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                client.connect(hostname=host, username=user, key_filename=key_filename, port=port, timeout=timeout)
                channel = client.invoke_shell()
                stdin = channel.makefile('wb')
                stdout = channel.makefile('rb')

                stdin.write('''
                            cd ~/labratfinder/
                            sudo service nginx stop
                            docker-compose restart scrapyd
                            docker-compose restart crawlera
                            exit
                ''')
                out = str(stdout.read())
                messages.append(out.replace("\\r\\n", "<br/>").replace("\\n", "<br/>").replace("\\r", "<br/>"))
                print(out)

                stdout.close()
                stdin.close()
                client.close()

            except Exception as e:
                print(e)
                alerts.append(str(e))

        if 'reboot_widget' in request.data:
            try:
                client = paramiko.SSHClient()
                client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                client.connect(hostname=host, username=user, key_filename=key_filename, port=port, timeout=timeout)
                channel = client.invoke_shell()
                stdin = channel.makefile('wb')
                stdout = channel.makefile('rb')

                stdin.write('''
                            cd ~/labratfinder/
                            sudo service nginx stop
                            docker-compose restart widget
                            exit
                ''')
                out = str(stdout.read())
                messages.append(out.replace("\\r\\n", "<br/>").replace("\\n", "<br/>").replace("\\r", "<br/>"))
                print(out)

                stdout.close()
                stdin.close()
                client.close()

            except Exception as e:
                print(e)
                alerts.append(str(e))

        if 'set_cancel' in request.data:
            if 'subscription_id' in request.data:
                ss = StripeSubscription.query.get(request.data['subscription_id'])
                ss.status = 'cancel'
                ss.canceled_at = datetime.datetime.now()
                db.session.merge(ss)
                db.session.commit()
    # Products for 1 months

    products = (db.session.query(Product.id.label('id'),
                                 Product.users_id.label('users_id'),
                                 Product.title.label('title'),
                                 Product.created_at.label('created_at'),
                                 Product.crawl_started_at.label('crawl_started_at'),
                                 Product.crawl_finished_at.label('crawl_finished_at'),
                                 Product.crawls_count.label('crawls_count'),
                                 Product.error.label('error'),
                                 Product.count_end_users.label('count_end_users'),
                                 Product.count_refs.label('count_refs'),
                                 Product.count_orgs.label('count_orgs'),
                                 User.email.label('email'))
                .select_from(Product)
                .outerjoin(User, User.id == Product.users_id)
                .filter(Product.created_at > datetime.datetime.now() - datetime.timedelta(days=30))
                .order_by(sql.desc(Product.created_at))
                .all()
                )

    users_activity = (db.session.query(
        User.email.label('email'),
        User.last_login_time.label('last_login_time'),
        GrantAccessUsers.email.label('granted_email'),
        GrantAccessUsers.last_login_time.label('granted_last_login_time'),
        GrantAccessUsers.is_deleted.label('is_deleted')
    )
                      .select_from(User)
                      .outerjoin(GrantAccessUsers, User.id == GrantAccessUsers.main_user_id)
                      .filter(sql.or_(GrantAccessUsers.last_login_time != None, User.last_login_time != None))
                      .order_by(sql.desc(User.id))
                      .all()
                      )

    users_genertes_1 = (db.session.query(
        User.email.label('user'),
        Product.title.label('title'),
        MailingListsGenerates.created_at.label('created_at'),
        MailingListsGenerates.items_count.label('items_count')
    )
                        .select_from(MailingListsGenerates)
                        .outerjoin(Product, Product.id == MailingListsGenerates.products_id)
                        .outerjoin(User, User.id == MailingListsGenerates.users_id)
                        # .filter(MailingListsGenerates.created_at > datetime.datetime.now() - datetime.timedelta(days=30))
                        .order_by(User.email, Product.title)
                        .subquery('users_genertes_1')
                        )
    window_p = {'partition_by': users_genertes_1.c.user, 'order_by': [sql.desc(users_genertes_1.c.created_at)]}
    users_genertes = (db.session.query(
        users_genertes_1.c.user.distinct().label('user'),
        sql.over(sql.func.first_value(users_genertes_1.c.title), **window_p).label('title'),
        sql.over(sql.func.first_value(users_genertes_1.c.created_at), **window_p).label('created_at'),
        sql.over(sql.func.first_value(users_genertes_1.c.items_count), **window_p).label('items_count')
    )
                      .select_from(users_genertes_1)
                      .all()
                      )
    dpr = str(data_production_ram).find('PID')
    dar = str(data_additional_ram).find('PID')

    active_subscriptions = (db.session.query(
        User.email.label('email'),
        StripeSubscription.id.label('id'),
        StripeSubscription.created.label('create'),
        StripeSubscription.start.label('start'),
        StripeSubscription.current_period_start.label('current_period_start'),
        StripeSubscription.current_period_end.label('current_period_end'),
        StripeSubscription.status.label('status'),
        StripeSubscription.plan_id.label('plan_id'),
        StripeSubscription.count_products_demo.label('count_products_demo'),
        Plan.title.label('plan_title'),
        Plan.products.label('products')
    )
                            .select_from(StripeSubscription)
                            .outerjoin(Plan, Plan.stripe_plan_id == StripeSubscription.plan_id)
                            .outerjoin(User, User.id == StripeSubscription.users_id)
                            .filter(StripeSubscription.status == 'active')
                            .order_by(User.email)
                            .all()
                            )

    return render_template('admin_page.html',
                           messages=messages,
                           alerts=alerts,
                           data_production=str(data_production).replace("\\n", "<br/>"),
                           data_additional=str(data_additional).replace("\\n", "<br/>"),
                           es_data=es_data,
                           products=products,
                           users_activity=users_activity,
                           users_generates=users_genertes,
                           widget_data=widget_data,
                           data_production_ram=str(data_production_ram)[:dpr].replace("\\n", "<br/>"),
                           data_additional_ram=str(data_additional_ram)[:dar].replace("\\n", "<br/>"),
                           active_subscriptions=active_subscriptions
                           )


@app.route('/promo_page', methods=['GET', 'POST'])
@basic_auth.required
def promo_page():
    messages = []
    alerts = []
    if request.method == 'POST':
        if 'email' in request.data:
            if re.match(r"[^@]+@[^@]+\.[^@]+", request.data['email'].lower()):
                user = User.query.filter_by(email=request.data['email'].lower()).first()
                if not user:
                    promo_user_verify = PromoUsers.query.filter_by(email=request.data['email'].lower()).first()
                    if not promo_user_verify:
                        promo_user = PromoUsers(email=request.data['email'],
                                                password=request.data['password'],
                                                company=request.data['company']
                                                )
                        db.session.add(promo_user)
                        db.session.commit()
                    else:
                        alerts.append("User already registered in Promo Page!")
                else:
                    alerts.append("User already registered!")
            else:
                alerts.append("Email not valid!!")

        if 'create_demo_user' in request.data:
            auth_user = PromoUsers.query.filter_by(email=request.data['user_email'].lower()).first()
            auth_user.count_products = int(request.data['cp'])
            db.session.merge(auth_user)
            db.session.commit()
            plan = Plan.query.get(23)
            user = User(company=auth_user.company,
                        email=auth_user.email.lower(),
                        password=password_encode(auth_user.password),
                        notifications=1)
            db.session.add(user)
            db.session.commit()
            wd = WidgetDesign(users_id=user.id, color=app.config['DEFAULT_WIDGET_COLOR'],
                              headline=app.config['DEFAULT_WIDGET_HEADLINE'],
                              text=app.config['DEFAULT_WIDGET_TEXT'],
                              content_settings=app.config['DEFAULT_WIDGET_CONTENT_SETTINGS'])
            db.session.add(wd)
            db.session.commit()
            if not user.stripe_subscription_id:
                customer_demo = stripe.Customer.create(email=request.data['user_email'])
                user.stripe_customer_id = customer_demo.id
                db.session.merge(user)

                if user.stripe_subscription_id == None:
                    subscription_demo = stripe.Subscription.create(
                        customer=customer_demo.id,
                        items=[{'plan': plan.stripe_plan_id}]
                    )
                    subscription_demo_obj = StripeSubscription(
                        id=subscription_demo.id,
                        users_id=user.id,
                        customer=subscription_demo.customer,
                        created=datetime.datetime.fromtimestamp(subscription_demo.created),
                        start=datetime.datetime.fromtimestamp(subscription_demo.start),
                        current_period_start=datetime.datetime.fromtimestamp(subscription_demo.current_period_start),
                        current_period_end=datetime.datetime.fromtimestamp(subscription_demo.current_period_end),
                        status=subscription_demo.status,
                        plan_id=subscription_demo.plan.id,
                        ended_at=(datetime.datetime.fromtimestamp(subscription_demo.ended_at)
                                  if subscription_demo.ended_at else None),
                        canceled_at=(datetime.datetime.fromtimestamp(subscription_demo.canceled_at)
                                     if subscription_demo.canceled_at else None),
                        count_products_demo=int(request.data['cp'])
                    )

                    db.session.add(subscription_demo_obj)
                    db.session.commit()
                    if user.stripe_subscription_id == None:
                        user.stripe_subscription_id = subscription_demo.id
                        db.session.merge(user)
                db.session.commit()
            else:
                alerts.append("User already has subscription!")

        if 'add_product' in request.data:
            auth_user = User.query.filter_by(email=request.data['user_email'].lower()).first()
            if auth_user:
                if auth_user.stripe_subscription_id:
                    plan = get_user_plan(auth_user)
                    count_products = Product.query.filter_by(users_id=auth_user.id, deleted=False).count()
                    if plan.products > count_products:
                        links = []
                        links.append(request.data['link'])
                        aliases = []
                        aliases.append(request.data['alias'])
                        product = Product(users_id=auth_user.id,
                                          title=request.data['title'],
                                          links=links,
                                          aliases=aliases,
                                          enabled=True,
                                          deleted=False,
                                          is_send_email=True)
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
                        schedule_crawler_job()

                    else:
                        alerts.append("Limit on product plan")
                else:
                    alerts.append("No plan selected")

            else:
                alerts.append("No user registered")

        if 'send_promo_mail' in request.data:
            promo_user = PromoUsers.query.filter_by(email=request.data['user_email'].lower()).first()
            grant_url = '{HTTP_PROTOCOL}://api.{DOMAIN}/count_links/{ID}'.format(
                HTTP_PROTOCOL=app.config['HTTP_PROTOCOL'],
                DOMAIN=app.config['DOMAIN'],
                ID=promo_user.id)
            send_mail(request.data['user_email'], "Invitation to labratfinder.com!",
                      (
                          "Hello, please follow the <a href='{grant_url}'>link</a> to access user account at the labratfinder.com."
                          "Your password is: {passwd} <br/><br/>"
                          "Should you have any questions, please contact us using the contact form on our website. "
                          "<br/><br/>Regards, "
                          "<br/>Labratfinder, LLC team ").format(grant_url=grant_url, passwd=promo_user.password))
            promo_user.date_promo_mail = datetime.datetime.now()
            db.session.merge(promo_user)
            db.session.flush()
            db.session.commit()

    emails = (db.session.query(PromoUsers.id.label('id'),
                               PromoUsers.email.label('email'),
                               PromoUsers.password.label('password'),
                               PromoUsers.company.label('company'),
                               PromoUsers.created_at.label('created_at_promo'),
                               PromoUsers.count_products.label('count_products'),
                               User.registered_at.label('create_at_demo_user'),
                               User.stripe_subscription_id.label('stripe_subscription_id'),
                               sql.func.min(Product.id.label('min_product_id')),
                               Product.title.label('product_title'),
                               Product.created_at.label('product_created_at'),
                               Product.count_end_users.label('count_end_users'),
                               Product.count_refs.label('count_refs'),
                               Product.count_orgs.label('count_orgs'),
                               Product.crawl_finished_at.label('crawl_finished_at'),
                               PromoUsers.date_promo_mail.label('date_promo_mail'),
                               PromoUsers.date_follow_link.label('date_follow_link')

                               )
              .select_from(PromoUsers)
              .outerjoin(User, User.email == PromoUsers.email)
              .outerjoin(Product, Product.users_id == User.id and Product.deleted == False)
              .group_by(PromoUsers.id, User.registered_at, Product.title, Product.created_at,
                        User.stripe_subscription_id,
                        Product.count_end_users, Product.count_refs, Product.count_orgs, Product.crawl_finished_at,
                        PromoUsers.count_products)
              .order_by(PromoUsers.id)
              .all())

    return render_template('promo_page.html', emails=emails, messages=messages, alerts=alerts)


@app.route('/test_widget/<code>', methods=['GET'])
@error_processing
def test_widget(code):
    return render_template('test_widget.html', code=code)


@app.route('/delete_user_grant', methods=['POST'])
@error_processing
def delete_user_grant():
    auth_user = get_auth_user()
    result = False
    request_content = request.get_json(silent=True)
    if auth_user:
        delete_user = GrantAccessUsers.query.filter_by(main_user_id=auth_user.id, id=request_content['id']).first()
        if delete_user:
            delete_user.is_deleted = True
            db.session.merge(delete_user)
            db.session.flush()
            db.session.commit()
            error = None
        else:
            error = 104  # NO_USER_IN_DATABASE
    else:
        error = 104  # NO_USER_IN_DATABASE
    return result_response(result, error)


@app.route('/get_granted_emails', methods=['POST'])
@error_processing
def get_granted_emails():
    auth_user = get_auth_user()
    result = False
    if auth_user:
        granted_users = GrantAccessUsers.query.filter_by(main_user_id=auth_user.id, is_deleted=False).all()
        result = []
        if granted_users:
            for gru in granted_users:
                result.append({
                    "id": gru.id,
                    "email": gru.email
                })
        error = None
    else:
        error = 104  # NO_USER_IN_DATABASE
    return result_response(result, error)


@app.route('/grant_access_user', methods=['POST'])
@error_processing
def grant_access_user():
    auth_user = get_auth_user()
    result = False
    request_content = request.get_json(silent=True)
    if auth_user:
        if re.match(r"[^@]+@[^@]+\.[^@]+", request_content['email'].lower()):
            user = User.query.filter_by(email=request_content['email'].lower()).first()
            already_grant_access_user = GrantAccessUsers.query.filter_by(email=request_content['email'].lower(),
                                                                         is_deleted=False).first()
            if not already_grant_access_user:
                if not user:
                    grant_access_user = GrantAccessUsers(main_user_id=auth_user.id,
                                                         email=request_content['email'].lower(),
                                                         password=auth_user.password,
                                                         first_hash=password_encode(auth_user.password)
                                                         )
                    db.session.add(grant_access_user)
                    db.session.commit()

                    grant_url = '{HTTP_PROTOCOL}://{DOMAIN}'.format(
                        HTTP_PROTOCOL=app.config['HTTP_PROTOCOL'],
                        DOMAIN=app.config['DOMAIN'])
                    send_mail(request_content['email'], "Invitation to labratfinder.com!",
                              (
                                  "Hello, please follow the <a href='{grant_url}'>link</a> to access user account at the labratfinder.com."
                                  "Your password is: {passwd} <br/><br/>"
                                  "Should you have any questions, please contact us using the contact form on our website. "
                                  "<br/><br/>Regards, "
                                  "<br/>Labratfinder, LLC team ").format(grant_url=grant_url,
                                                                         passwd=auth_user.password))
                    error = None
                    result = True
                else:
                    error = 506  # User already has an account
            else:
                error = 507  # User already granted
        else:
            error = 107  # EMAIL_NOT_VALID
    else:
        error = 104  # NO_USER_IN_DATABASE
    return result_response(result, error)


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
        user.email_confirmed_at = datetime.datetime.now()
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
        granted_user = GrantAccessUsers.query.filter_by(email=request_content['email'].lower(),
                                                        is_deleted=False).first()
        if user:
            user = User.query.filter_by(email=request_content['email'].lower(),
                                        password=password_encode(request_content['password'])).first()
            if user:
                result = format_user_info(user)
                error = None
            else:
                error = 102  # SIGNIN_PASWORD_NOT_MATCH
        elif granted_user:
            granted_user = GrantAccessUsers.query.filter_by(email=request_content['email'].lower(),
                                                            password=request_content['password'],
                                                            is_deleted=False).first()
            if granted_user:
                user = User.query.get(granted_user.main_user_id)
                result = format_user_info(user, granted_user.id)
                error = None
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
        granted_user = GrantAccessUsers.query.filter_by(email=request_content['email'].lower(),
                                                        is_deleted=False).first()
        if user is None and granted_user is None:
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
                    confirm_url = '{HTTP_PROTOCOL}://{DOMAIN}/auth/confirm/{email}/{user_id}'.format(
                        HTTP_PROTOCOL=app.config['HTTP_PROTOCOL'],
                        DOMAIN=app.config['DOMAIN'],
                        email=user.email,
                        user_id=str(user.id))
                    send_mail(user.email,
                              "Please confirm registration at Labratfinder.com",
                              ("Congratulation, you are now registered at Labratfinder.com and ready to bring your "
                               "marketing and sales to the new level! Please confirm your email by clicking the "
                               "following <a href ='{confirm_url}'>link</a><br/><br/>"
                               "Should you have any questions, please contact us using the contact form on our website."
                               "<br/><br/>Regards, "
                               "<br/>Customers Care Team"
                               "<br/>Labratfinder, LLC").format(confirm_url=confirm_url))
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
        granted_user = GrantAccessUsers.query.filter_by(email=request_content['email'].lower(),
                                                        is_deleted=False).first()
        if user:
            user.reset_hash = password_encode(user.password + str(user.id))
            db.session.merge(user)
            db.session.flush()
            db.session.commit()
            result = True
            reset_url = '{HTTP_PROTOCOL}://{DOMAIN}/auth/restore_by/{reset_hash}'.format(
                HTTP_PROTOCOL=app.config['HTTP_PROTOCOL'],
                DOMAIN=app.config['DOMAIN'],
                reset_hash=user.reset_hash)
            send_mail(user.email, "Reset Password!",
                      ("Hello, someone (maybe you) requested password reset for your Labratfinder.com account, to "
                       "reset the passwords please follow the <a href='{reset_url}'>link</a><br/><br/>"
                       "If you haven’t requested password reset, please ignore this email.<br/><br/>"
                       "Should you have any questions, please contact us using the contact form on our website. "
                       "<br/><br/>Regards, "
                       "<br/>Labratfinder, LLC team ").format(reset_url=reset_url))
        elif granted_user:
            granted_user.first_hash = password_encode(granted_user.password + str(granted_user.id))
            db.session.merge(granted_user)
            db.session.flush()
            db.session.commit()
            result = True
            reset_url = '{HTTP_PROTOCOL}://{DOMAIN}/auth/restore_by/{reset_hash}'.format(
                HTTP_PROTOCOL=app.config['HTTP_PROTOCOL'],
                DOMAIN=app.config['DOMAIN'],
                reset_hash=granted_user.first_hash)
            send_mail(granted_user.email, "Reset Password!",
                      ("Hello, someone (maybe you) requested password reset for your Labratfinder.com account, to "
                       "reset the passwords please follow the <a href='{reset_url}'>link</a><br/><br/>"
                       "If you haven’t requested password reset, please ignore this email.<br/><br/>"
                       "Should you have any questions, please contact us using the contact form on our website. "
                       "<br/><br/>Regards, "
                       "<br/>Labratfinder, LLC team ").format(reset_url=reset_url))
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
    granted_user = GrantAccessUsers.query.filter_by(first_hash=request_content['hash'].lower(),
                                                    is_deleted=False).first()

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
    elif granted_user:
        if len(request_content['password']) >= 6:
            granted_user.password = request_content['password']
            granted_user.reset_password_at = datetime.datetime.utcnow()
            user = User.query.get(granted_user.main_user_id)
            result = format_user_info(user, granted_user.id)
            error = None
            db.session.merge(granted_user)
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
                    count_products = Product.query.filter_by(users_id=auth_user.id, deleted=False).count()
                    if plan.products > count_products:
                        product = Product(users_id=auth_user.id,
                                          title=verify_on_valid(request_content['title']),
                                          links=request_content['links'],
                                          aliases=request_content['aliases'],
                                          enabled=True,
                                          deleted=False)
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
                        result = prepare_product_info(product, product_settings,
                                                      ObjectView({'references_count': 0,
                                                                  'scientists_count': 0,
                                                                  'organizations_count': 0}))
                        schedule_crawler_job()
                        error = None
                        for email in app.config['DEV_EMAILS']:
                            send_mail(email, "Labratfinder product added",
                                      "User:\n<code></code>\nproduct:\n<code>{product}</code>".format(
                                          #  user=auth_user.email,
                                          product=product.title)
                                      )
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
    if 'id' in request_content and 'title' in request_content and 'links' in request_content \
            and 'aliases' in request_content:
        if auth_user:
            if validate_aliases_array(request_content['aliases']):
                product_id = hashids.decode(request_content['id'])[0]
                product = Product.query.filter_by(id=product_id, users_id=auth_user.id,
                                                  deleted=False).first()
                if product:
                    product.title = verify_on_valid(request_content['title'])
                    product.links = request_content['links']
                    product.aliases = request_content['aliases']
                    db.session.merge(product)
                    db.session.flush()
                    db.session.commit()
                    product = Product.query.get(product_id)
                    product_settings = ProductsSetting.query.filter_by(products_id=product.id,
                                                                       users_id=auth_user.id).first()
                    counts = get_entities_counts([product.id])
                    result = prepare_product_info(product, product_settings, counts[product.id])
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
        product_id = hashids.decode(request_content['id'])[0]
        product = Product.query.filter_by(id=product_id, users_id=auth_user.id).first()
        if product:
            product.deleted = True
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


@app.route('/plans', methods=['POST'])
@error_processing
def plans():
    plans = (db.session.query(Plan)
             .filter(Plan.active == True,
                     Plan.is_dev == (not app.config['STRIPE']['LIVE_MODE']))
             .order_by(Plan.is_yearly.asc(), Plan.price.asc())
             .all())
    result = []
    for plan in plans:
        result.append({
            "id": plan.id,
            "products": plan.products,
            "title": plan.title,
            "price": plan.price,
            "discount": plan.discount,
            "yearly": plan.is_yearly
        })

    try:
        auth_user = get_auth_user()
        request_content = request.get_json(silent=True)
        if request_content.get('session_status', None) == 'cancelled':
            session = (db.session.query(StripeCheckoutSession)
                       .filter(StripeCheckoutSession.users_id == auth_user.id)
                       .filter(StripeCheckoutSession.status == 0)
                       .first())
            session.changed = datetime.datetime.utcnow()
            session.status = -1
            db.session.commit()
    except:
        'No auth'
    return result_response(result, None)


@app.route('/generate_mailing_list', methods=['POST'])
@error_processing
def generate_mailing_list():
    auth_user = get_auth_user()
    result = None
    error = None
    if auth_user:
        request_content = request.get_json(silent=True)
        product_id = hashids.decode(request_content.get('product_id', ''))[0]
        selected_ids = request_content.get('ids', None)
        query = request_content.get('query', None)
        queried_ids = []
        if not selected_ids and query:
            queried_ids = es_query_filter(query, product_id)['authors']
        filter_conds = request_content.get('filter', None)
        fields = request_content.get('fields', None)
        mailing_list_sort_order = {'1': 'ma.first_name, ma.last_name', '2': 'ma.cited_by', '3': 'last_publication.date'}
        csv = ""
        product = Product.query.filter_by(id=product_id, users_id=auth_user.id, deleted=False).first()
        if product:
            array_advanced = {"Date": "date",
                              "Co-author": "co_author",
                              "Cited by": "cited_by",
                              "Corr. author": "corr_author"
                              }
            query_coauthors = ("SELECT da.aid as maid, count(da.id) AS count_co\n"
                               " FROM ({product_authors_query}) AS da\n"
                               " WHERE da.aid NOT IN (SELECT UNNEST(md.correspondence) AS corr\n"
                               "                      FROM product_results AS pr \n"
                               "                      LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id\n"
                               "                      WHERE pr.products_id = {product_id})\n"
                               " GROUP BY maid\n").format(product_authors_query=gen_product_authors_query(product.id),
                                                          product_id=product.id,
                                                          )

            query_corresp = ("SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count_corr\n"
                             " FROM product_results AS pr\n"
                             " LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id\n"
                             " WHERE pr.products_id = {product_id} \n"
                             " GROUP BY corr\n").format(product_id=product.id)

            query_last_pub = (" SELECT DISTINCT aid, \n"
                              " FIRST_VALUE(id) OVER (PARTITION BY aid ORDER BY date DESC) as last_id,  \n"
                              " FIRST_VALUE(date) OVER (PARTITION BY aid ORDER BY date DESC) as date,\n"
                              " FIRST_VALUE(title) OVER (PARTITION BY aid ORDER BY date DESC) as publication_title,\n"
                              " FIRST_VALUE(url) OVER (PARTITION BY aid ORDER BY date DESC) publication_url\n"
                              " FROM (\n"
                              "   SELECT DISTINCT md.id, unnest(md.authors) as aid , md.publish_date::DATE  as date, md.title, md.url \n"
                              "   FROM merged_data AS md \n"
                              "   LEFT JOIN product_results AS pr ON merged_data_id = id\n"
                              "   WHERE pr.products_id = {product_id} \n"
                              "   GROUP BY md.id\n"
                              "   ORDER BY aid\n"
                              " ) as authors_data\n"
                              " ORDER BY aid\n").format(product_id=product.id)

            sql_query = ("SELECT DISTINCT ma.id, ma.first_name, ma.last_name, ma.email, ma.cited as cited_by,\n"
                         " (ma.email IS NOT NULL AND (ma.email_check_result IS NULL OR ma.email_set_by_user IS NOT NULL"
                         "  OR (mod(ma.email_check_result, 100) > {good_deliverability_value} "
                         "   AND (ma.email_match_value >= {min_email_match_value} " 
                         "    OR email_variants IS NULL)))) AS show_email,"
                         " length(email_variants::text) > 3 AS has_variants,"
                         " FIRST_VALUE(gr.id) OVER (PARTITION BY ma.id ORDER BY gr.id DESC) as georid,\n"
                         " FIRST_VALUE(mo.id) OVER (PARTITION BY ma.id ORDER BY gr.id DESC) as laorgid,\n"
                         "  CASE WHEN coauthors.count_co IS NULL THEN 0 ELSE coauthors.count_co END as co_author,\n"
                         "  CASE WHEN correspondents.count_corr IS NULL THEN 0 ELSE correspondents.count_corr END as corr_author\n"
                         " FROM ({product_authors_query}) as da\n"
                         " LEFT JOIN merged_data as md ON md.id = da.id \n"
                         " LEFT JOIN merged_authors AS ma ON ma.id = da.aid\n"
                         " LEFT JOIN merged_data_author_organizations as mdao ON da.id = mdao.data_id\n"
                         "  AND da.aid = mdao.author_id\n"
                         " LEFT JOIN merged_organizations as mo ON mdao.organization_id = mo.id\n"
                         " LEFT JOIN geocoding_results AS gr ON mo.geocoding_result_id = gr.id\n"
                         " LEFT JOIN ({query_coauthors}) AS coauthors ON coauthors.maid = ma.id\n"
                         " LEFT JOIN ({query_corresp}) as correspondents ON correspondents.corr = ma.id\n"
                         " WHERE  \n" +
                         (" da.aid IN ({ids})" if selected_ids else ('{conditions}' + ('AND da.aid IN ({ids})'
                                                                                       if queried_ids else ''))) +
                         " GROUP BY ma.id, coauthors.count_co, correspondents.count_corr, gr.id, mo.id \n "
                         " \n").format(product_authors_query=gen_product_authors_query(product_id),
                                       product_id=product.id,
                                       ids=",".join(str(x) for x in (selected_ids or queried_ids)),
                                       sort=mailing_list_sort_order[str(request_content['sort'])],
                                       conditions=generate_filter_conditions(filter_conds),
                                       query_coauthors=query_coauthors,
                                       query_corresp=query_corresp,
                                       publish_date_cond=app.config['PUBLISH_DATE_COND'],
                                       min_email_match_value=app.config['MIN_EMAIL_MATCH_VALUE'],
                                       good_deliverability_value=app.config['GOOD_DELIVERABILITY_VALUE'])
            result_query_for_filter_by_corr_and_co = (
                " SELECT ma.*, last_publication.*, \n"
                " gr.postal_code  as zip, gr.country  as country, gr.city  as city, gr.administrative_area_level_2  as adm_area\n"
                " , gr.administrative_area_level_1  as state, gr.administrative_area_level_3  as street, \n"
                " CASE WHEN length(mo.department)::boolean      THEN concat(mo.department, ', ', mo.organization)      ELSE mo.organization END as addressee,\n"
                " gr.formatted_address  as postal_address,"
                " mo.raw_text  as alternative_address\n"
                " FROM ({sql_query}) AS ma\n"
                " LEFT JOIN ({query_last_pub}) as last_publication\n"
                " ON last_publication.aid = ma.id\n"
                " LEFT JOIN geocoding_results as gr\n"
                " ON gr.id = ma.georid\n"
                " LEFT JOIN merged_organizations as mo\n"
                " ON mo.id = ma.laorgid\n"
                " WHERE {conditions} AND (ma.first_name IS NOT NULL OR ma.last_name IS NOT NULL )"
                "ORDER BY {sort} ASC"
                "").format(
                sql_query=sql_query,
                query_last_pub=query_last_pub,
                sort=mailing_list_sort_order[str(request_content['sort'])],
                conditions=generate_filter_conditions_advanced(filter_conds, array_advanced)
            )

            authors = db.engine.execute(result_query_for_filter_by_corr_and_co, filter_conds)
            data = authors.fetchall()

            if fields['date']:
                csv = csv + "DATE;"
            if fields['name']:
                csv += "NAME;FIRSTNAME;MIDDLENAME;LASTNAME;"
            if fields['email']:
                csv += "EMAIL;"
            if fields['citations']:
                csv += "CITED;"
            if fields['mailing_address']:
                csv += '"ADDRESSEE";"ADDRESS GEO CODED";"ZIP";"COUNTRY";"STATE";"CITY";"ADDRESS FROM PUBLICATION";"PUBLICATION TITLE";"PUBLICATION URL";'
                # csv += '""ADDRESS GEO CODED";"ADDRESS FROM PUBLICATION";'
            csv += "\r\n"

            format_str = lambda s: str(s) if s else ''

            for val in data:
                if fields['date']:
                    csv += format_str(val.date) + ";"
                if fields['name']:
                    splitted_name = format_str(val.first_name).split(' ')
                    first_name = val.first_name
                    middle_name = ""
                    if len(splitted_name) > 1:
                        first_name = splitted_name[0]
                        middle_name = splitted_name[1]

                    name = "\"" + format_str(val.first_name) + " " + format_str(
                        val.last_name) + "\"" + ";" + "\"" + format_str(first_name) + "\"" + ";" + "\"" + format_str(
                        middle_name) + "\"" + ";" + "\"" + format_str(val.last_name) + "\"" + ";"
                    csv = csv + name
                if fields['email']:
                    csv += (format_str(val.email) if val.show_email else '') + ";"
                if fields['citations']:
                    csv += format_str(val.cited_by) + ";"
                if fields['mailing_address']:
                    csv += '"' + format_str(val.addressee) + '";'
                if fields['mailing_address']:
                    csv += '"' + format_str(val.postal_address) + '";'
                    csv += '"' + format_str(val.zip) + '";'
                    csv += '"' + format_str(val.country) + '";'
                    csv += '"' + format_str(val.state) + '";'
                    csv += '"' + format_str(val.city) + '";' if val.city else '"' + format_str(val.adm_area) + '";'
                # csv += '"' + format_str(val.street) + '";'
                if fields['mailing_address']:
                    csv += '"' + format_str(val.alternative_address) + '";'
                    csv += '"' + format_str(val.publication_title).replace('\r', '').replace('\n', '').replace('\"',
                                                                                                               '\'') + '";'
                    csv += '"' + format_str(val.publication_url) + '";'
                csv += "\r\n"
            # result = base64.encodebytes(gzip.compress(bytes(csv, 'utf-8'))).decode('utf-8')

            s3 = boto3.resource('s3')
            filename = 'mailing_list_{}_{}.csv'.format(request_content.get('product_id', ''),
                                                       math.floor(datetime.datetime.now().timestamp()))
            result = s3.Bucket(app.config['AWS_BUCKET']) \
                .put_object(Key='csv/{}'.format(filename), Body=bytes(csv, 'utf-8'), ACL='public-read',
                            Expires=(datetime.datetime.now() + datetime.timedelta(days=1)))
            result = app.config['AWS_PUBLIC_URL'] + result.key
            db.session.add(MailingListsGenerates(filename=filename, users_id=auth_user.id, products_id=product_id,
                                                 items_count=len(data), ids=selected_ids, fields=fields, query=query,
                                                 sort=request_content['sort'], filter=filter_conds,
                                                 is_all=request_content.get('select_all', False)))
            db.session.commit()
        else:
            error = 114  # NO_PRODUCT_IN_DATABASE
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/track_mailing_list_download', methods=['POST'])
@error_processing
def track_mailing_list_download():
    auth_user = get_auth_user()
    result = None
    error = None
    if auth_user:
        request_content = request.get_json(silent=True)
        filename = request_content.get('filename', None)

        db.session.query(MailingListsGenerates) \
            .filter(MailingListsGenerates.filename == filename) \
            .update({MailingListsGenerates.downloaded_at: datetime.datetime.now()}, synchronize_session=False)
        db.session.commit()
    else:
        error = 111  # NO_AUTH
    return result_response(result, error)


@app.route('/content_settings', methods=['POST'])
@error_processing
def content_settings():
    auth_user = get_auth_user()
    result = None
    request_content = request.get_json(silent=True)
    product_id = hashids.decode(request_content.get('product_id', ''))[0]
    product_settings = ProductsSetting.query.filter_by(products_id=product_id, users_id=auth_user.id).first()
    if product_settings is None:
        product_settings = ProductsSetting(products_id=product_id,
                                           end_users_enabled=True,
                                           end_users_scientists=True,
                                           end_users_organizations=True,
                                           references_enabled=True,
                                           references_images=True,
                                           users_id=auth_user.id)
        db.session.add(product_settings)
    if product_settings:
        product_settings.end_users_enabled = bool(request_content['end_users_enabled'])
        product_settings.end_users_scientists = bool(request_content['end_users_options']['scientists'])
        product_settings.end_users_organizations = bool(request_content['end_users_options']['organizations'])
        product_settings.references_enabled = bool(request_content['references_enabled'])
        product_settings.references_images = bool(request_content['references_options']['images'])
        db.session.merge(product_settings)
        db.session.flush()
        db.session.commit()
        result = True
        error = None
        if app.config['IS_CACHE_ENABLED']:
            clear_cache('product_end_point:product_id:{}*'.format(str(product_id)))
    else:
        error = 117  # NO_PRODUCT_SETTINGS_IN_DATABASE
    return result_response(result, error)


@app.route('/settings', methods=['GET'])
@error_processing
def settings():
    auth_user = get_auth_user()
    granted_user = get_granted_user()
    show_grant_user_block = True
    if granted_user:
        show_grant_user_block = False
    result = None
    if auth_user:
        plan = get_user_plan(auth_user)
        result = {"plans_id": plan.id if plan else None,
                  "user_discount": auth_user.user_discount,
                  "notification_frequency": auth_user.notifications,
                  "company": auth_user.company,
                  "show_grant_user_block": show_grant_user_block}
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
    granted_user = get_granted_user()
    result = None
    request_content = request.get_json(silent=True)
    if granted_user and granted_user.password == request_content['old_password']:
        granted_user.password = request_content['new_password']
        db.session.merge(granted_user)
        db.session.flush()
        db.session.commit()
        result = True
        error = None
    elif auth_user.password == password_encode(request_content['old_password']):
        auth_user.password = password_encode(request_content['new_password'])
        db.session.merge(auth_user)
        db.session.flush()
        db.session.commit()
        result = True
        error = None
    else:
        if auth_user.password == password_encode(request_content['old_password']):
            auth_user.password = password_encode(request_content['new_password'])
            db.session.merge(auth_user)
            db.session.flush()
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
    error = None
    request_content = request.get_json(silent=True)
    if auth_user:
        PS_array = ProductsSetting.query.filter_by(users_id=auth_user.id)
        for val in PS_array:
            val.end_users_enabled = bool(request_content['content']['end_users_enabled'])
            val.end_users_scientists = bool(request_content['content']['end_users_options']['scientists'])
            val.end_users_organizations = bool(request_content['content']['end_users_options']['organizations'])
            val.references_enabled = bool(request_content['content']['references_enabled'])
            val.references_images = bool(request_content['content']['references_options']['images'])
        wd = WidgetDesign.query.filter_by(users_id=auth_user.id).first()
        if wd:
            wd.color = request_content['color']
            wd.headline = request_content['headline']
            wd.text = request_content['text']
            wd.content_settings = request_content['content']
            result = wd.toDict()
            del result['users_id']
            result['content'] = result['content_settings']
            del result['content_settings']
            error = None
        db.session.commit()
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
        products_data = (db.session.query(Product)
                         .filter(Product.id == ProductsSetting.products_id)
                         .filter(ProductsSetting.users_id == auth_user.id)
                         .filter(Product.deleted == False)
                         .filter(sql.func.lower(Product.title).like("%{}%".format(request_content['query'])))
                         .limit(request_content['items_per_page'])
                         .offset(int(request_content['page']) * int(request_content['items_per_page']))
                         .all())
        products = []
        if len(products_data) > 0:
            counts = get_entities_counts([p.id for p in products_data if not p.error and
                                          (p.crawls_count > app.config['MIN_CRAWLS_COUNT']
                                           or app.config['SHOW_PROCESSING_PRODUCTS'])])
            default_counts = ObjectView({
                'references_count': 0,
                'scientists_count': 0,
                'organizations_count': 0})
            for product in products_data:
                products.append(prepare_product_info(product, None, counts.get(product.id, default_counts)))

            sort_fns = {'title': lambda k: k['title'],
                        'enabled': lambda k: k["enabled"],
                        'scientists.total': lambda k: k["scientists"]["total"],
                        'references.total': lambda k: k["references"]["total"]}
            if request_content['sort']['field'] in sort_fns.keys():
                products = sorted(products, key=sort_fns.get(request_content['sort']['field']),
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
    product_id = hashids.decode(request_content.get('product_id', ''))[0]
    product = Product.query.filter_by(users_id=auth_user.id, id=product_id).first()
    if product:
        product.enabled = not product.enabled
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
        product_id = hashids.decode(request_content['id'])[0]
        #product = Product.query.filter_by(id=product_id, users_id=auth_user.id).first()
        product = (db.session.query(Product)
                         .filter(Product.id == ProductsSetting.products_id)
                         .filter(ProductsSetting.users_id == auth_user.id)
                         .filter(ProductsSetting.products_id == product_id)
                         .first())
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

                counts = ObjectView({
                    'references_count': 0,
                    'scientists_count': 0,
                    'organizations_count': 0})

                if not product.error and (product.crawls_count >= app.config['MIN_CRAWLS_COUNT']
                                          or app.config['SHOW_PROCESSING_PRODUCTS']):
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
                    result['end_users_scientists'] = {"result": scientists_data}

                    organizations_per_page = int(items_per_page
                                                 .get('end_users_organizations',
                                                      request.cookies.get('end_users_organizations_rows_per_page',
                                                                          request_content.get('items_per_page', {})
                                                                          .get('organizations', 10))))
                    organizations_data = organizations_function(product.id, "scientists_count", "DESC",
                                                                organizations_per_page, request_content['page'])
                    result['end_users_organizations'] = {"result": organizations_data}

                    references_per_page = int(items_per_page
                                              .get('references',
                                                   request.cookies.get('references_rows_per_page',
                                                                       request_content.get('items_per_page', {})
                                                                       .get('references', 10))))
                    references_data = references_function(product.id, 'date', "DESC", references_per_page,
                                                          request_content['page'], request_content.get('query', None))

                    result['references'] = {"result": references_data}
                    counts = ObjectView({
                        'references_count': references_data['total'],
                        'scientists_count': scientists_data['total'],
                        'organizations_count': organizations_data['total']})

                result['product'] = prepare_product_info(product, product_settings, counts, auth_user.id)
                if app.config['IS_CACHE_ENABLED']:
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
        result = get_product_geofilter_entities(hashids.decode(request_content['product_id'])[0],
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
    product_id = hashids.decode(request_content.get('product_id', ''))[0]

    sort_order_arr = {"1": "ASC", "2": "DESC"}
    if "sort" in request_content:
        if "field" in request_content["sort"]:
            sort_field = request_content["sort"]["field"]
            if sort_field == "select":
                sort_field = "cited_by"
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
    filter = request_content.get('filter', None)
    if auth_user:
        if app.config['IS_CACHE_ENABLED']:
            result = cache.get('product_end_users_scientists_list:' +
                               'product_id:' + str(product_id) +
                               'request_content:' + json.dumps(request_content) +
                               'user_id:' + str(auth_user.id)
                               )

        if result is None:
            result = scientists_function(product_id, sort_field, sort_order, request_content['items_per_page'],
                                         request_content['page'], request_content['query'], filter)
            if app.config['IS_CACHE_ENABLED']:
                cache.set('product_end_users_scientists_list:' +
                          'product_id:' + str(product_id) +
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
    product_id = hashids.decode(request_content.get('product_id', ''))[0]

    if auth_user:
        if app.config['IS_CACHE_ENABLED']:
            result = cache.get('product_end_users_organizations_list:' +
                               'product_id:' + str(product_id) +
                               'request_content:' + json.dumps(request_content) +
                               'user_id:' + str(auth_user.id)
                               )
        if result is None:
            result = organizations_function(product_id, sort_field, sort_order, request_content['items_per_page'],
                                            request_content['page'], query, filter_string)
            if app.config['IS_CACHE_ENABLED']:
                cache.set('product_end_users_organizations_list:' +
                          'product_id:' + str(product_id) +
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
    product_id = hashids.decode(request_content.get('product_id', ''))[0]

    if auth_user:
        if app.config['IS_CACHE_ENABLED']:
            result = cache.get('product_references_list:' +
                               'product_id:' + str(product_id) +
                               'request_content:' + json.dumps(request_content) +
                               'user_id:' + str(auth_user.id)
                               )
        if result is None:
            result = references_function(product_id, sort_field, sort_order, request_content['items_per_page'],
                                         request_content['page'], request_content['query'])
            if app.config['IS_CACHE_ENABLED']:
                cache.set('product_references_list:' +
                          'product_id:' + str(product_id) +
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
    product_id = hashids.decode(request_content.get('product_id', ''))[0]
    query = request_content.get('query', None)
    if auth_user:
        if app.config['IS_CACHE_ENABLED']:
            result = cache.get('organization_scientists_list:' +
                               'product_id:' + str(product_id) +
                               'organization_id:' + str(request_content['organization_id']) +
                               'request_content:' + json.dumps(request_content) +
                               'user_id:' + str(auth_user.id)
                               )
        if result is None:
            result = scientists_function(product_id, sort_field, sort_order,
                                         request_content.get('items_per_page', 10), request_content['page'],
                                         query=query,
                                         filter_conds={'organization_id': request_content['organization_id']}
                                         )
            if app.config['IS_CACHE_ENABLED']:
                cache.set('organization_scientists_list:' +
                          'product_id:' + str(product_id) +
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
    product_id = hashids.decode(request_content.get('product_id', ''))[0]

    if auth_user:
        product_res = ProductResults.query.filter_by(products_id=product_id,
                                                     merged_data_id=request_content['reference_id']).first()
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


@app.route('/widget_api_doc')
def widget_api_doc():
    return render_template('widget_api_doc.html')

@app.route('/widget', methods=['POST'])
@error_processing
def widget():
    result = {}
    request_content = request.get_json(silent=True)
    default_limit = 10
    token = request_content.get('token', None)
    target = [i for i in ['references', 'end_users_scientist', 'end_users_organization'] if i in request_content]
    if token:
        product_td = get_product_data_from_token(token)
        if not product_td:
            raise Exception('508', "BAD_WIDGET_TOKEN")
        user_id = product_td.get('user_id', None)
        product_id = product_td.get('product_id', None)
        if product_id:
            product =  Product.query.get(product_id)
    else:
        url = request_content.get('url', None)
        user_id = request_content.get('user_id', None)
        if not url:
            raise Exception('401', "PRODUCT_NOT_FOUND")
        if 'labratfinder.com/widget-demo' in url:
            match = re.search(r'widget-demo/(.*)$', url)
            if not match:
                raise Exception('401', "PRODUCT_NOT_FOUND")
            (product_id) = hashids.decode(match.group(1))
            if not product_id:
                raise Exception('401', "PRODUCT_NOT_FOUND")
            product = (db.session.query(Product)
                       .filter(Product.id == product_id)
                       .first())
            if product:
                user_id = product.users_id
        else:
            product = (db.session.query(Product)
                       .filter(Product.users_id == user_id)
                       .filter(Product.links.any(request_content['url'].strip('/')))
                       .first())
    if not product:
        raise Exception('401', "PRODUCT_NOT_FOUND")
    if not product.enabled:
        raise Exception('402', "WIDGET_IS_DISABLED")
    if not user_id:
        raise Exception('504', "NO_USER_ID")
    if not user_id == product.users_id:
        raise Exception('505', "WRONG_USER_ID")

    filter_query = request_content.get('query', None)
    es_filter = es_query_filter(filter_query, product.id) if filter_query else None

    if not target or len(target) == 3:
        request_content = {
            'references': {
                'sort': int(WidgetSortReferences(2)),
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
        refs_query = (db.session.query(MergedData, ProductResults, Journals)
                      .filter(MergedData.id == ProductResults.merged_data_id)
                      .filter(MergedData.journal_lower == Journals.title_lower)
                      .filter(ProductResults.products_id == product.id)
                      .filter(ProductResults.enabled == True)
                      .filter(MergedData.publish_date != None)
                      .with_entities(MergedData.id, MergedData.citations, MergedData.publish_date, MergedData.payed,
                                     MergedData.title, MergedData.url, MergedData.journal, MergedData.journal,
                                     Journals.if_sjr,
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
                           'if': val.if_sjr.replace(',', '.'),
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
    send_mail('an@labratfinder.com', 'New message from labratfinder.com', json.dumps(request.get_json(silent=True)),
              is_transactional=False)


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


@app.route('/start_stripe_session', methods=['POST'])
@error_processing
def start_stripe_session():
    result = False
    error = None
    request_content = request.get_json(silent=True)
    auth_user = get_auth_user()
    plan_id = request_content.get('plan_id', None)
    if not plan_id:
        raise Exception('502', "NO_PLAN_ID")
    plan = Plan.query.get(plan_id)
    if not plan:
        raise Exception('503', "BAD_PLAN_ID")
    if plan.id == 23:  # Demo
        customer_demo = stripe.Customer.create(email=auth_user.email)
        auth_user.stripe_customer_id = customer_demo.id
        db.session.merge(auth_user)

        if auth_user.stripe_subscription_id == None:
            subscription_demo = stripe.Subscription.create(
                customer=customer_demo.id,
                items=[{'plan': plan.stripe_plan_id}]
            )
            subscription_demo_obj = StripeSubscription(
                id=subscription_demo.id,
                users_id=auth_user.id,
                customer=subscription_demo.customer,
                created=datetime.datetime.fromtimestamp(subscription_demo.created),
                start=datetime.datetime.fromtimestamp(subscription_demo.start),
                current_period_start=datetime.datetime.fromtimestamp(subscription_demo.current_period_start),
                current_period_end=datetime.datetime.fromtimestamp(subscription_demo.current_period_end),
                status=subscription_demo.status,
                plan_id=subscription_demo.plan.id,
                ended_at=(datetime.datetime.fromtimestamp(subscription_demo.ended_at)
                          if subscription_demo.ended_at else None),
                canceled_at=(datetime.datetime.fromtimestamp(subscription_demo.canceled_at)
                             if subscription_demo.canceled_at else None)
            )

            db.session.add(subscription_demo_obj)
            if auth_user.stripe_subscription_id == None:
                auth_user.stripe_subscription_id = subscription_demo.id
                db.session.merge(auth_user)
        db.session.commit()
        result = True
    else:
        session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            customer_email=auth_user.email,
            subscription_data={
                'items': [{
                    'plan': plan.stripe_plan_id,
                }],
            },
            success_url='{}://{}/dashboard?session_status=success&session_id={}'
                .format(app.config['HTTP_PROTOCOL'], app.config['DOMAIN'], '{CHECKOUT_SESSION_ID}'),
            cancel_url='{}://{}/dashboard/plans?session_status=cancelled'
                .format(app.config['HTTP_PROTOCOL'], app.config['DOMAIN']),
        )
        db.session.add(StripeCheckoutSession(id=session.id,
                                             users_id=auth_user.id,
                                             plan_id=plan.stripe_plan_id))
        db.session.commit()
        result = session.id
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
        if event.type == 'checkout.session.completed':
            session = db.session.query(StripeCheckoutSession) \
                .filter(StripeCheckoutSession.id == event.data.object.id).first()
            session.status = 1
            session.changed = datetime.datetime.utcnow()
            session.subscription_id = event.data.object.subscription
        elif 'customer.subscription' in event.type:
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
        elif event.type == 'customer.created':
            user = (db.session.query(User)
                    .filter(User.email == event.data.object.email)
                    .all())
            if user:
                user[0].stripe_customer_id = event.data.object.id
            else:
                print("User not found!")
                return "User not found", 400
        elif event.type == 'customer.deleted':
            user = (db.session.query(User)
                    .filter(sql.or_(User.stripe_customer_id == event.data.object.id,
                                    User.email == event.data.object.email))
                    .all())
            if user:
                user[0].stripe_customer_id = None
            else:
                print("User not found!")
                return "User not found", 400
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


@app.route('/health', methods=['GET'])
def health():
    return "OK", 200


@app.route('/get_email_variants', methods=['POST'])
@error_processing
def get_email_variants():
    request_content = request.get_json(silent=True)
    auth_user = get_auth_user()
    result = []
    error = None
    if auth_user:
        author: MergedAuthor = db.session.query(MergedAuthor).filter(MergedAuthor.id == request_content['id']).first()
        if not author:
            raise Exception('900', "BAD_REQUEST")
        email_variants = []
        if author.email:
            check_result = db.session.query(EmailValidation).filter(EmailValidation.merged_authors_id == author.id,
                                                          EmailValidation.email == author.email).all()
            if not check_result:
                email_variants += [author.email]
            else:
                result.append({'email': author.email,
                               'email_match_value': author.email_match_value,
                               'validity': check_result[0].validity,
                               'deliverability': check_result[0].deliverability})
        if author.email_variants and type(author.email_variants) == dict:
            email_variants += [v for v in author.email_variants.get('parsing', [])]
            if author.email_variants.get('google', None):
                vars = (author.email_variants['google'].get('variants', [])
                        if type(author.email_variants['google']) == dict else author.email_variants['google'])
                email_variants += [v[0] for v in vars]
            email_variants = list(set(email_variants))
            if email_variants:
                validation_result = author.email_variants.get('validation_result', {})
                new_variants = [e for e in email_variants if e not in validation_result]
                pva = PerfectValidationApi()
                if new_variants:
                    validation_result.update(pva.validate_batch(new_variants) if new_variants else {})
                for email, check_result in validation_result.items():
                    result.append({'email': email,
                                   'email_match_value': check_name_email_match_value(author.first_name,
                                                                                     author.last_name, email),
                                   'validity': check_result['validity'],
                                   'deliverability': check_result['deliverability']})
                    db.session.merge(gen_email_validation_model(ObjectView({'id': author.id,
                                                                            'email': email}), check_result))
                if new_variants:
                    ev = author.email_variants
                    ev['validation_result'] = validation_result
                    author.email_variants = None
                    db.session.merge(author)
                    author.email_variants = ev
                    db.session.merge(author)
                    db.session.commit()
                result = sorted(result, key=lambda x: x['email_match_value'], reverse=True)
    else:
        error = 111  # NO_AUTH

    return result_response(result, error)


@app.route('/set_email_variant', methods=['POST'])
@error_processing
def set_email():
    request_content = request.get_json(silent=True)
    auth_user = get_auth_user()
    result = []
    error = None
    if auth_user:
        email = request_content.get('email', None)
        manual = request_content.get('manual', None)
        force = request_content.get('force', None)
        id = request_content.get('id', None)
        author: MergedAuthor = db.session.query(MergedAuthor).filter(MergedAuthor.id == id).all()
        if not author or not email or not id:
            raise Exception('900', "BAD_REQUEST")
        author = author[0]
        db.session.merge(UsersEmailSuggestions(users_id=auth_user.id, merged_authors_id=author.id, suggestion=email))
        check_result = None
        pva = PerfectValidationApi()
        if manual and not force:
            check_result = pva.validate_one(email)
            db.session.merge(gen_email_validation_model(ObjectView({'id': author.id, 'email': email}), check_result))
            if not check_result['validity'] or not check_result['deliverability']:
                db.session.commit()
                raise Exception('601', "EMAIL_UNDELIVERABLE")
        else:
            check_result = (author.email_variants.get('validation_result', {}).get(email, None)
                            if type(author.email_variants) == dict else None)
        author.email = email
        author.email_set_by_user = auth_user.id
        author.email_match_value = check_name_email_match_value(author.first_name, author.last_name, email)
        author.email_check_result = pva.email_check_result(check_result)
        db.session.merge(author)
        db.session.commit()
        result = True
    else:
        error = 111  # NO_AUTH

    return result_response(result, error)
