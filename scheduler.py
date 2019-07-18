import datetime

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


if app.config['NEED_INIT'] and app.config['SCHEDULE_JOBS']:
    scheduler = APScheduler()
    scheduler.init_app(app)
    scheduler.start()

    scheduler.add_job(id='send_mail', func=send_mail_after_adding_product, trigger='interval', minutes=5)
    scheduler.add_job(id='schedule_email_finder', func=schedule_email_finder_job, trigger='interval', hours=2)
    scheduler.add_job(id='schedule_crawler_job', func=schedule_crawler_job, trigger='interval', hours=1)
