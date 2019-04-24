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
            send_mail(user.email, "Labratfinder: add product.", 'Product "' + product.title + '" is added!')

def test_job():
    with app.app_context():
        app.logger.debug('Test job working')
    print('test job prints')


def init_scheduler(application):
    need_init = True
    if app.config['UWSGI_IMPORT']:
        import uwsgi

        if uwsgi.worker_id() != uwsgi.workers[0]['id']:
            need_init = False
        print('uwsgi imported\nfirst worker: {}'.format('true' if uwsgi.worker_id() == uwsgi.workers[0]['id']
                                                        else 'false'))
    else:
        print('uwsgi not imported')

    if not need_init:
        return

    scheduler = APScheduler()
    scheduler.init_app(application)
    scheduler.start()

    scheduler.add_job(id='send_mail', func=send_mail_after_adding_product, trigger='interval', minutes=5)
    scheduler.add_job(id='test_job', func=test_job, trigger='interval', seconds=5)
