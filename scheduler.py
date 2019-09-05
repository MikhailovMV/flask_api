import datetime
import urllib.request
import paramiko 
import json
from flask_apscheduler import APScheduler

from functions import app, db, send_mail, schedule_crawler_job
from tomograph_db_models.models import Product, User
from scrapyd_api import ScrapydAPI


def send_mail_after_adding_product():
    DELTA_MINUTES = 10
    with app.app_context():
        products_crawled = (db.session.query(Product)
                            .filter(Product.is_send_email == False)
                            .filter(Product.crawl_finished_at > (datetime.datetime.now() -
                                                                 datetime.timedelta(minutes=DELTA_MINUTES)))
                            .filter(Product.crawls_count >= app.config['MIN_CRAWLS_COUNT'])
                            .all())
        for product in products_crawled:
            product.is_send_email = True
            db.session.merge(product)
            db.session.flush()
            db.session.commit()
            user = User.query.get(product.users_id)
            send_mail(user.email, "New product " + product.title + " successfully added",
                      ("Hello,  new product {product_title} successfully added to your dashboard. You can now start "
                       "generating mailing lists and integrating your website widget.<br/><br/>"
                       "Should you have any questions, please contact us using the contact form on our website."
                       "<br/><br/>Regards, "
                       "<br/>Labratfinder, LLC team "
                       "<br/>https://labratfinder.com ").format(product_title=product.title), False)


def test_job():
    with app.app_context():
        app.logger.debug('Test job working')
    print('test job prints')


def schedule_email_finder_job():
    with app.app_context():
        scrapyd = ScrapydAPI(app.config['SCRAPYD']['HOST'], auth=(app.config['SCRAPYD']['USERNAME'],
                                                                  app.config['SCRAPYD']['PASSWORD']))
        jobs = scrapyd.list_jobs(app.config['SCRAPYD']['PROJECT'])
        email_jobs_ids = [j['id'] for j in jobs['pending'] if j.get('spider', None) == 'EmailFinderSpider']
        if email_jobs_ids:
            for id in email_jobs_ids:
                scrapyd.cancel(app.config['SCRAPYD']['PROJECT'], id)
        emailfinder_schedule_res = scrapyd.schedule(app.config['SCRAPYD']['PROJECT'], 'EmailFinderSpider')
        app.logger.info('schedule emailfinder job result %s', emailfinder_schedule_res)


def verify_services():
    host = 'labratfinder.com'
    user = 'ubuntu'
    port = 2255
    key_filename = '/home/ubuntu/labratfinder/.ssh/shrick.pem'
    #key_filename = '/home/vagrant/.ssh/shrick.pem'
    timeout = 60

    host_es = 'es.labratfinder.com'
    user_es = 'ubuntu'
    port_es = 22


    es_data = ""
    widget_data = ""
    is_trouble = False
    log_to_send = ""

    try:
        es_data = urllib.request.urlopen("http://es.labratfinder.com").read(1000)
        es_data = json.loads(es_data)
        if es_data.get('cluster_name', '') == "docker-cluster" :
            es_data = "ElasticSearch is Up!"
        else:
            es_data = "ElasticSearch is Down!"
            is_trouble = True
    except:
        es_data = "ElasticSearch is Down!"
        is_trouble = True


    if is_trouble:

        try:
            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            client.connect(hostname=host_es, username=user_es, key_filename=key_filename, port=port_es, timeout=timeout)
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
            log_to_send = log_to_send + str(out.replace("\\r\\n", "<br/>").replace("\\n", "<br/>").replace("\\r", "<br/>"))
            print(out)

            stdout.close()
            stdin.close()
            client.close()

        except Exception as e: 
            print(e)
            log_to_send = log_to_send + "<br/>" + str(e)

    is_trouble = False

    try:
        widget_data = urllib.request.urlopen("http://widget.labratfinder.com/labratfinder-widget.min.js").read(1000)
        widget_data = str(widget_data) if widget_data else ''
        if widget_data and widget_data.find('function(e)') != - 1 :
            widget_data = "Widget is Up!"
        else:
            widget_data = "Widget is Down!"
            is_trouble = True
    except:
        widget_data = "Widget is Down!"
        is_trouble = True

    
    if is_trouble:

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
            log_to_send = log_to_send + str(out.replace("\\r\\n", "<br/>").replace("\\n", "<br/>").replace("\\r", "<br/>"))
            print(out)

            stdout.close()
            stdin.close()
            client.close()

        except Exception as e: 
            print(e)
            log_to_send = log_to_send + "<br/>" + str(e)
    
    if log_to_send != "":
        for email in app.config['DEV_EMAILS']:
            send_mail(email,  es_data + " " + widget_data + " Service Reboot Log in message.", log_to_send)


if app.config['NEED_INIT'] and app.config['SCHEDULE_JOBS']:
    scheduler = APScheduler()
    scheduler.init_app(app)
    scheduler.start()

    scheduler.add_job(id='send_mail', func=send_mail_after_adding_product, trigger='interval', minutes=5)
    scheduler.add_job(id='schedule_email_finder', func=schedule_email_finder_job, trigger='interval', hours=2)
    scheduler.add_job(id='schedule_crawler_job', func=schedule_crawler_job, trigger='interval', hours=1)
    scheduler.add_job(id='verify_services', func=verify_services, trigger='interval', minutes=5)
