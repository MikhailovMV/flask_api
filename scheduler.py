import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from functions import app, db, send_mail
from tomograph_db_models.models import Product, User

scheduler = BackgroundScheduler()


def send_mail_after_adding_product():
    DELTA_MINUTES = 10
    with app.app_context():
        products_crawled = (db.session.query(Product).filter(Product.is_send_email == False)
                            .filter(
            Product.crawl_finished_at > datetime.datetime.now() - datetime.timedelta(minutes=DELTA_MINUTES))
                            .all())
        for product in products_crawled:
            product.is_send_email = True
            db.session.merge(product)
            db.session.flush()
            db.session.commit()
            user = User.query.get(product.users_id)
            send_mail(user.email, "Labratfinder: add product.", 'Product "' + product.title + '" is added!')


scheduler.add_job(send_mail_after_adding_product, 'interval', minutes=5)


def test_job():
    app.logger.warn('Test job working')


scheduler.add_job(test_job(), 'interval', seconds=1)
