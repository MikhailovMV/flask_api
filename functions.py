import hashlib
import logging
import os
import re
import time
from enum import Enum
from functools import wraps
from traceback import format_exc

import jwt
import requests
# import uwsgidecorators
from elasticsearch import Elasticsearch
from flask import request, make_response
from flask_api import FlaskAPI, status
from flask_basicauth import BasicAuth
from flask_caching import Cache
from flask_cors import CORS
from flask_migrate import Migrate, upgrade
from hashids import Hashids
from redis import Redis
from scrapyd_api import ScrapydAPI
from sqlalchemy import case, func, event
from sqlalchemy.engine import Engine

from tomograph_db_models.models import *

app = FlaskAPI('labratfinder')
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
CORS(app)
basic_auth = BasicAuth(app)
db.init_app(app)

hashids = Hashids(app.config['HASHIDS_SALT'], min_length=5)
redis_client = Redis(host=app.config['CACHE_CONFIG']['CACHE_REDIS_HOST'],
                     port=app.config['CACHE_CONFIG']['CACHE_REDIS_PORT'],
                     password=app.config['CACHE_CONFIG']['CACHE_REDIS_PASSWORD'])

app.config['NEED_INIT'] = True
if app.config['UWSGI_IMPORT']:
    import uwsgi

    if uwsgi.worker_id() != uwsgi.workers()[0]['id']:
        app.config['NEED_INIT'] = False
    print('uwsgi imported\nfirst worker: {}'.format('true' if uwsgi.worker_id() == uwsgi.workers()[0]['id']
                                                    else 'false'))
else:
    print('uwsgi not imported')

cache = Cache(config=app.config['CACHE_CONFIG'])
cache.init_app(app)

es = Elasticsearch([app.config['ELASTIC_SEARCH_HOST']])

with app.app_context():
    if app.config['NEED_INIT']:
        app.logger.debug('start migrations')
        migrate = Migrate(app, db)
        upgrade(directory=os.path.join('.', 'migrations'))

    if os.environ.get('FLASK_DEBUG', False):
        logging.basicConfig()
        logger = logging.getLogger('labratfinder.sqltime')
        logger.setLevel(logging.DEBUG)


        @event.listens_for(Engine, "before_cursor_execute")
        def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            conn.info.setdefault('query_start_time', []).append(time.time())
            logger.debug("Start Query: {}".format(statement))


        @event.listens_for(Engine, "after_cursor_execute")
        def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            total = time.time() - conn.info['query_start_time'].pop(-1)
            logger.debug("Query Complete! Total Time: {}".format(total))


def parseint(string):
    return int("".join([x for x in string if x.isdigit()]))


def send_mail(dest_email, subject, email_text, is_transactional=True):
    if app.config['IS_SEND_EMAILS']:
        with app.app_context():
            resp = requests.post('https://api.elasticemail.com/v2/email/send',
                                 data={'apikey': app.config['ELASTIC_EMAIL']['API_KEY'],
                                       'subject': subject,
                                       'from': app.config['ELASTIC_EMAIL']['MAIL_FROM'],
                                       'fromName': 'Labratfinder',
                                       'to': dest_email,
                                       'bodyHtml':app.config['EMAIL_HEAD'] + email_text + app.config['EMAIL_SUB_TEXT'],
                                       'isTransactional': is_transactional},
                                 verify=False)
            app.logger.info('send_mail to {} resp:\n{}'.format(dest_email, resp))


def password_encode(password):
    return hashlib.md5(password.encode('utf-8')).hexdigest()


def get_user_by_token(token):
    try:
        jwt_auth = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms='HS256')
        if 'id' in jwt_auth:
            user = User.query.get(jwt_auth['id'])
            return user
    except Exception as e:
        return None


def get_auth_user() -> User:
    # https://pythonhosted.org/Flask-JWT/
    # https://flask-jwt-extended.readthedocs.io/en/latest/index.html
    user = None
    if request.headers.get('token') is not None:
        user = get_user_by_token(request.headers.get('token'))
    elif 'token' in request.cookies:
        user = get_user_by_token(request.cookies['token'])
    elif 'token' in request.data:
        user = get_user_by_token(request.data['token'])
    if not user:
        raise Exception('111', 'NO_AUTH')
    return user


def result_response(result, error=None, token=None, logout=False):
    if error is None:
        Response = {
            "success": True,
            "result": result
        }
    else:
        Response = {
            "success": False,
            "result": result,
            "error": {"error_code": error,
                      "error_text": app.config['ERROR_CODES'][str(error)],
                      }
        }
    Response = make_response(Response)
    if token is not None and logout == False:
        Response.set_cookie('token', token)
    elif logout == True:
        Response.delete_cookie('token')
    return Response, status.HTTP_200_OK


def get_token_from_data(id, email):
    return jwt.encode({'id': id, 'email': email}, app.config['JWT_SECRET_KEY'], algorithm='HS256').decode('utf-8')


def get_data_from_token(token):
    return jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithm='HS256')


def validate_link(link):
    regex = re.compile(
        r'^(?:http|ftp)s?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    return re.match(regex, link)


def validate_links_array(links_array):
    for val in links_array:
        if not validate_link(val):
            return False
    return True


def validate_aliases_array(aliases_array):
    for val in aliases_array:
        if val == "":
            return False
    return True


def verify_on_valid(val, type_var=0):
    return val
    types = {0: "string", 1: "number"}
    if val == "":
        raise Exception("120")
    if type_var == 1:
        if not val.isnumeric():
            raise Exception("109")
    return val


# ===========================SQL=========================
def generate_filter_conditions_advanced(filter_conds, array_advanced):
    conditions = [" 1=1 "]
    if filter_conds:
        if filter_conds.get('advanced', None):
            for val in filter_conds['advanced']:
                if val['column'] != "" and val['condition'] != "" and val['value'] != "":
                    if val['column'] == 'Date':
                        val['value'] = datetime.datetime.strptime(val['value'], '%m/%d/%Y').strftime("%Y-%m-%d %H:%M:%S.%f")    
                    conditions.append(
                        " " + array_advanced[val['column']] + " " + val['condition'] + " '" + val['value'] + "' ")
    return "AND".join(conditions)


def generate_filter_conditions(filter_conds):
    conditions = [" 1=1 "]
    if filter_conds:
        if filter_conds.get('organization_id', None):
            conditions.append(" mo.id = {} ".format(filter_conds['organization_id']))
        if filter_conds.get('country', None):
            conditions.append(" gr.country = '" + filter_conds['country'] + "' ")
        if filter_conds.get('state', None):
            conditions.append(" gr.administrative_area_level_1 = '" + filter_conds['state'] + "' ")
        if filter_conds.get('city', None):
            conditions.append(" gr.city = '" + filter_conds['city'] + "' ")
        if filter_conds.get('zip', None):
            conditions.append(" gr.postal_code = '" + filter_conds['zip'] + "' ")
        if filter_conds.get('new', None):
            conditions.append(" q_all.is_new = " + str(filter_conds['new']) + " ")
    return "AND".join(conditions)


def es_query_filter(query, product_id):
    result = {'ids': [], 'authors': []}

    if query != "":
        references_ids = (db.session.query(ProductResults)
                          .filter(ProductResults.products_id == product_id)
                          .with_entities(ProductResults.merged_data_id)
                          .all())
        res = es.search(index="main-index", body={
            "from": 0,
            "size": 10000,
            "query": {
                "bool": {
                    "must": [
                        {"terms": {
                            "_id": [ref.merged_data_id for ref in references_ids]
                        }},
                        {"match_phrase": {"body": query}}
                    ],

                }
            }
        })

        for hit in res['hits']['hits']:
            result['authors'] = list(set(result['authors']) | set(hit["_source"]["authors"]))
            result['ids'].append(hit["_source"]["id"])

    return result


def organizations_function(product_id, sort_field, sort_order, items_per_page, page, query="", filter_conds=None):
    result_authors = es_query_filter(query, product_id)['authors']

    filter_additional = ""
    if len(result_authors) > 0:
        filter_additional = " AND ma.id IN (" + ",".join(str(x) for x in [0, *result_authors]) + ") "
    elif query:
        filter_additional = "AND 1 = 2"
    sql_query = (
        "SELECT count(*) OVER() AS full_count, mo.id as id, count(DISTINCT ma.id) as scientists_count, "
        " CASE WHEN length(mo.organization)::boolean THEN "
        "  CASE WHEN length(mo.department)::boolean THEN concat(mo.department, ', ', mo.organization) "
        "  ELSE mo.organization END ELSE mo.raw_text END as title,"
        " CASE WHEN gr.formatted_address IS NULL THEN mo.raw_text ELSE gr.formatted_address END as address"
        " FROM merged_organizations as mo "
        " LEFT JOIN merged_data_author_organizations AS mdao ON mo.id = mdao.organization_id "
        " LEFT JOIN merged_authors AS ma ON  ma.id = mdao.author_id "
        " LEFT JOIN merged_data AS md ON mdao.data_id = md.id "
        " LEFT JOIN product_results AS pr ON pr.merged_data_id = md.id "
        " LEFT JOIN geocoding_results AS gr ON mo.geocoding_result_id = gr.id "
        " WHERE pr.products_id = {product_id} AND md.publish_date IS NOT NULL {filter_additional} AND {conditions}"
        " GROUP BY mo.id, gr.formatted_address "
        " ORDER BY {sort_field} {sort_order}"
        " LIMIT {items_per_page}"
        " OFFSET {offset}").format(product_id=product_id,
                                   sort_field=sort_field,
                                   sort_order=sort_order,
                                   items_per_page=items_per_page,
                                   filter_additional=filter_additional,
                                   conditions=generate_filter_conditions(filter_conds),
                                   offset=int(page) * int(items_per_page))
    organizations = db.engine.execute(sql_query)
    data = organizations.fetchall()

    return data


def scientists_function(product_id, sort_field, sort_order, items_per_page, page, query="", filter=None):
    array_advanced = {"Date": "date",
                      "Co-author": "co_author",
                      "Cited by": "cited_by",
                      "Corr. author": "corr_author"
                      }
    result_authors = es_query_filter(query, product_id)['authors']

    query_all_condition = "1=1"
    if len(result_authors) > 0:
        query_all_condition = "ma.id IN ({})".format(",".join(str(id) for id in [0, *result_authors]))
    elif query:
        query_all_condition = "LOWER(ma.last_name) LIKE '%%{}%%'".format(query)

    query_all = ("SELECT DISTINCT ma.id as id, ma.first_name as first_name, ma.last_name as last_name, md.id as data_id,"
                 "  ma.email as email, false as is_new, ma.cited as cited_by, MAX(md.publish_date) as date"
                 " FROM merged_authors AS ma"
                 " LEFT JOIN (SELECT id, unnest(authors) as aid FROM merged_data) as mda ON mda.aid = ma.id"
                 " LEFT JOIN merged_data AS md ON mda.id = md.id"
                 " LEFT JOIN product_results as pr ON md.id = pr.merged_data_id"
                 " WHERE pr.products_id = {product_id} AND md.publish_date IS NOT NULL AND {query_condition}"
                 " GROUP BY md.id, ma.id, ma.first_name, ma.last_name, ma.email, ma.cited ").format(
        product_id=product_id, query_condition=query_all_condition)

    query_coauthors = ("SELECT ma.id as maid, count(md.id) AS count_co FROM merged_data AS md"
                       " LEFT JOIN merged_data_author_organizations AS mdao ON md.id = mdao.data_id"
                       " LEFT JOIN merged_authors AS ma ON ma.id = mdao.author_id"
                       " WHERE ma.id NOT IN (SELECT UNNEST(md.correspondence) AS corr"
                       "                      FROM product_results AS pr "
                       "                      LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id"
                       "                      WHERE pr.products_id = {product_id}) AND md.publish_date IS NOT NULL"
                       " AND ma.id IN (SELECT UNNEST(md.authors) AS author"
                       "                FROM product_results AS pr"
                       "                LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id"
                       "                WHERE pr.products_id = {product_id}) AND md.publish_date IS NOT NULL"
                       " AND md.publish_date IS NOT NULL"
                       " GROUP BY maid").format(product_id=product_id)

    query_corresp = ("SELECT corrs.corr as corr, corrs.count as count_corr"
                     " FROM (SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count"
                     "        FROM product_results AS pr"
                     "        LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id"
                     "        WHERE pr.products_id = {product_id} AND md.publish_date IS NOT NULL"
                     "        GROUP BY corr) AS corrs"
                     " GROUP BY corrs.corr, corrs.count").format(product_id=product_id)

    result_query = ("SELECT  q_all.id, q_all.first_name, q_all.last_name, q_all.email, "
                    "  q_all.is_new, q_all.cited_by, q_all.date, array_agg(mo.id) as organizations_ids, "
                    "  MIN(CASE WHEN gr.formatted_address IS NULL THEN mo.raw_text ELSE "
                    "   CASE WHEN length(mo.organization)::boolean THEN "
                    "    concat(CASE WHEN length(mo.department)::boolean THEN concat(mo.department, ', ', mo.organization)"
                    "    ELSE mo.organization END, ', ', gr.formatted_address) ELSE mo.raw_text END END) as postal_address,"
                    "  CASE WHEN coauthors.count_co IS NULL THEN 0 ELSE coauthors.count_co END  as co_author,"
                    "  CASE WHEN correspondents.count_corr IS NULL THEN 0 ELSE correspondents.count_corr END as corr_author"
                    " FROM ({query_all}) as q_all "
                    " LEFT JOIN merged_data_author_organizations AS mdao ON mdao.author_id = q_all.id AND mdao.data_id = q_all.data_id"
                    " LEFT JOIN merged_organizations AS mo ON mo.id = mdao.organization_id"
                    " LEFT JOIN geocoding_results AS gr ON mo.geocoding_result_id = gr.id"
                    " LEFT JOIN ({query_coauthors}) AS coauthors ON coauthors.maid = q_all.id"
                    " LEFT JOIN ({query_corresp}) as correspondents ON correspondents.corr = q_all.id"
                    " WHERE {conditions}"
                    " GROUP BY q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by,"
                    "  q_all.date, co_author, corr_author"
                    " ORDER BY {sort_field} {sort_order}").format(
        query_all=query_all,
        query_coauthors=query_coauthors,
        query_corresp=query_corresp,
        conditions=generate_filter_conditions(filter),
        sort_field=sort_field,
        sort_order=sort_order
    )

    result_query_for_filter_by_corr_and_co = (
        "SELECT *, count(*) OVER() AS full_count FROM ({result_query}) AS rq WHERE {conditions}"
        " LIMIT {items_per_page}"
        " OFFSET {offset}").format(
        result_query=result_query,
        conditions=generate_filter_conditions_advanced(filter, array_advanced),
        items_per_page=items_per_page,
        offset=int(page) * int(items_per_page)
    )

    all_scientist = db.engine.execute(result_query_for_filter_by_corr_and_co)
    all_scientist = all_scientist.fetchall()

    return all_scientist


def references_function(product_id, sort_field, sort_order, items_per_page, page, query=""):
    result_refs = es_query_filter(query, product_id)['ids']

    query_condition = "1 = 1"
    if len(result_refs) > 0:
        query_condition = "md.id IN  ({})".format(",".join(str(id) for id in [0, *result_refs]))
    #elif query:
    #    query_condition = "LOWER(title) LIKE '%%{}%%'".format(query)
    elif query:
         query_condition = "1 = 2"
    sql_query = (
        "SELECT count(*) OVER() AS full_count, md.id, citations, publish_date as date, md.title, md.url, md.journal,"
        "  false as is_new, pr.enabled as enabled"
        # ", 0 AS if_value "
        ", CASE WHEN jr.if_sjr IS NULL THEN '0' ELSE REPLACE(jr.if_sjr, ',', '.') END as if_value"
        " FROM merged_data AS md"
        " LEFT JOIN product_results AS pr ON md.id = pr.merged_data_id"
        " LEFT JOIN journals AS jr ON jr.title_lower = md.journal_lower"
        " WHERE pr.products_id = {product_id} AND md.publish_date IS NOT NULL"
        "  AND {query_condition}"
        " ORDER BY {sort_field} {sort_order}"
        " LIMIT {items_per_page}"
        " OFFSET {offset}").format(
        product_id=product_id,
        query_condition=query_condition,
        sort_field=sort_field,
        sort_order=sort_order,
        items_per_page=items_per_page,
        offset=int(page) * int(items_per_page))

    references = db.engine.execute(sql_query)
    data = references.fetchall()

    return data


class ObjectView(object):
    def __init__(self, d):
        self.__dict__ = d

    def __getitem__(self, item):
        return getattr(self, item)


def get_entities_counts(products_ids, es_filter=None):
    sql_query = ("SELECT products_id, count(DISTINCT merged_data_id) as references_count,"
                 "  count(DISTINCT md.aid) as scientists_count,"
                 "  count(DISTINCT dao.organization_id) as organizations_count"
                 " FROM product_results as pr"
                 " LEFT JOIN (SELECT id, unnest(authors) as aid FROM merged_data WHERE publish_date IS NOT NULL) as md"
                 "  ON md.id = pr.merged_data_id AND products_id IN ({products_ids})"
                 " LEFT JOIN merged_data_author_organizations AS dao ON md.aid = dao.author_id AND md.id = dao.data_id"
                 " WHERE {filter_conditions}"
                 " GROUP BY products_id").format(
        products_ids=','.join(str(id) for id in [0, *products_ids]),
        filter_conditions=('md.id IN ({ids})'.format(ids=','.join(str(id) for id in [0, *es_filter['ids']]))
                           if es_filter else '1=1')
    )
    query = db.engine.execute(sql_query)
    data = query.fetchall()
    d = dict([(v.products_id, v) for v in data])
    return {id: d.get(id, ObjectView({'references_count': 0, 'scientists_count': 0, 'organizations_count': 0}))
            for id in products_ids}


def merged_data_with_pmc():
    query = ("SELECT ma.id, ma.authors, ma.title, ma.abstract, ma.keywords, ma.journal, pd.body"
             " FROM merged_data AS ma"
             " LEFT JOIN pmc_data AS pd ON ma.pmc_id = pd.id"
             " WHERE ma.pmc_id IS NOT NULL")
    data = db.engine.execute(query)
    data = data.fetchall()
    return data


class ExtendedEnum(Enum):
    def __new__(cls, value, field):
        member = object.__new__(cls)
        member._value_ = value
        member.field = field
        return member

    def __int__(self):
        return self.value


class FilterEntityType(ExtendedEnum):
    COUNTRY = 1, GeocodingResults.country
    STATE = 2, GeocodingResults.administrative_area_level_1
    CITY = 3, GeocodingResults.city
    ZIP = 4, GeocodingResults.postal_code


def get_product_geofilter_entities(product_id: int, entity_type: FilterEntityType,
                                   parent_entities: [{'title': str, 'type': FilterEntityType}] = None):
    query = (db.session.query(ProductResults, MergedDataAuthorOrganizations, MergedOrganization, GeocodingResults)
             .filter(ProductResults.products_id == product_id)
             .filter(ProductResults.merged_data_id == MergedDataAuthorOrganizations.data_id)
             .filter(MergedDataAuthorOrganizations.organization_id == MergedOrganization.id)
             .filter(MergedOrganization.geocoding_result_id == GeocodingResults.id)
             .with_entities(entity_type.field.label('entity'))
             .distinct(entity_type.field.label('entity')))
    if parent_entities:
        for parent in parent_entities:
            query = query.filter(FilterEntityType(int(parent['type'])).field == parent['title'])
    entities = query.all()
    return {
        'entity': int(entity_type),
        'items': [{'title': e.entity, 'type': int(entity_type)} for e in entities if e.entity]
    }


class EndUsersType(ExtendedEnum):
    SCIENTIST = 1, 'scientist'
    ORGANIZATION = 2, 'organization'


class WidgetSortReferences(ExtendedEnum):
    DATE = 1, MergedData.publish_date.desc()
    CITATIONS = 2, MergedData.citations.desc()


class WidgetSortEndUserScientist(ExtendedEnum):
    NAME = 1, [MergedAuthor.first_name.asc(), MergedAuthor.last_name.asc()]
    CITED_BY = 2, [MergedAuthor.cited.desc()]


class WidgetSortEndUserOrganization(ExtendedEnum):
    TITLE = 1, case([(func.length(MergedOrganization.organization) > 0,
                      case([(func.length(MergedOrganization.department) > 0,
                             func.concat(MergedOrganization.department, ', ',
                                         MergedOrganization.organization))],
                           else_=MergedOrganization.organization))],
                    else_=MergedOrganization.raw_text).label('title')
    NUMBER_OF_SCIENTISTS = 2, func.count(MergedDataAuthorOrganizations.author_id).label('scientists_count')


def error_processing(function):
    @wraps(function)
    def wrappper(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except KeyError as e:
            app.logger.warn('%s', format_exc())
            print(format_exc())
            return result_response(None, 121)  # KEY_ERROR

        except Exception as e:
            if str(e.args[0]) in app.config['ERROR_CODES']:
                error = str(e.args[0])
            else:
                error = 999  # UNKNOWN_ERROR
            print(format_exc())
            app.logger.warn('%s', format_exc())
            return result_response(None, error)

    return wrappper


def schedule_crawler_job():
    with app.app_context():
        try:
            if not app.config['SCRAPYD']['HOST']:
                return app.logger.info('scrapyd disabled')
            scrapyd = ScrapydAPI(app.config['SCRAPYD']['HOST'], auth=(app.config['SCRAPYD']['USERNAME'],
                                                                      app.config['SCRAPYD']['PASSWORD']))
            jobs = scrapyd.list_jobs(app.config['SCRAPYD']['PROJECT'])
            count_pending_jobs = len([j for j in jobs['pending']
                                      if j.get('spider', None) == app.config['SCRAPYD']['SPIDER']])
            if not count_pending_jobs:
                schedule_res = scrapyd.schedule(app.config['SCRAPYD']['PROJECT'],
                                                app.config['SCRAPYD']['SPIDER'])
                app.logger.info('schedule crawler job result %s', schedule_res)
            else:
                app.logger.info('crawler job already pending')
        except Exception:
            app.logger.warning('schedule_crawler_job Exception:\n%s', format_exc())


def get_user_plan(user: User) -> Plan or None:
    if user.stripe_subscription_id:
        plan = (db.session.query(Plan, StripeSubscription)
                .filter(Plan.stripe_plan_id == StripeSubscription.plan_id)
                .filter(StripeSubscription.id == user.stripe_subscription_id)
                .filter(StripeSubscription.status == StripeSubscriptionStatus.ACTIVE.field)
                .with_entities(Plan.id, Plan.products, Plan.title, Plan.price, Plan.discount)
                .all())
        if plan:
            return plan[0]
    return None


def format_user_info(auth_user: User) -> dict:
    token = get_token_from_data(auth_user.id, auth_user.email)
    result = {'id': auth_user.id,
              'token': token,
              'email': auth_user.email,
              'company': auth_user.company,
              'plan': None
              }
    plan = get_user_plan(auth_user)
    if plan:
        result['plan'] = {
            "id": plan.id,
            "products": plan.products,
            "title": plan.title,
            "price": plan.price,
            "discount": plan.discount
        }
    return result


class StripeSubscriptionStatus(ExtendedEnum):
    INCOMPLETE = 1, 'incomplete'
    INCOMPLETE_EXPIRED = 2, 'incomplete_expired'
    TRIALING = 3, 'trialing'
    ACTIVE = 4, 'active'
    PAST_DUE = 5, 'past_due'
    CANCELED = 6, 'canceled'
    UNPAID = 7, 'unpaid'


def prepare_product_info(product, product_settings, counts):
    return {"id": hashids.encode(product.id),
            "enabled": product.enabled,
            "title": product.title,
            "aliases": product.aliases,
            "links": product.links,
            "scientists": {
                "total": counts.scientists_count,
                "new": 0
            },
            "organizations": {
                "total": counts.organizations_count,
                "new": 0
            },
            "references": {
                "total": counts.references_count,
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
                    "images": product_settings.references_images,
                }
            } if product_settings else None,
            "status": {
                "crawl_started_at": product.crawl_started_at,
                "crawl_finished_at": product.crawl_finished_at,
                "error": product.error
            }
            }


def clear_cache(pattern):
    redis_client.eval('''return redis.call('del', 'fakekey', unpack(redis.call('keys', ARGV[1])))''', 0,
                      '{}{}'.format(app.config['CACHE_CONFIG']['CACHE_KEY_PREFIX'], pattern))
