import datetime

from flask_apscheduler import APScheduler

from functions import app, db, send_mail
from tomograph_db_models.models import Product, User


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
                "Hello,  new product  " + product.title + " successfully added to your dashboard. You can now start generating mailing lists and integrating your website widget. "

                "<br/><br/>Should you have any questions, please contact us using the contact form on our website. "

                "<br/><br/>Regards, "
                "<br/>Labratfinder, LLC team "
                "<br/>https://labratfinder.com "
                )


def test_job():
    with app.app_context():
        app.logger.debug('Test job working')
    print('test job prints')


if app.config['NEED_INIT']:
    scheduler = APScheduler()
    scheduler.init_app(app)
    scheduler.start()

    scheduler.add_job(id='send_mail', func=send_mail_after_adding_product, trigger='interval', minutes=5)
