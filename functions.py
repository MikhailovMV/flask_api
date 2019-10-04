import hashlib
import logging
import os
import re
import time
from difflib import SequenceMatcher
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
if app.config['IS_CACHE_ENABLED']:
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
                                       'bodyHtml': app.config['EMAIL_HEAD'] + email_text + app.config['EMAIL_SUB_TEXT'],
                                       'isTransactional': is_transactional},
                                 verify=False)
            app.logger.info('send_mail to {} resp:\n{}'.format(dest_email, resp))


def password_encode(password):
    return hashlib.md5(password.encode('utf-8')).hexdigest()


def get_granted_user():
    user = None
    if request.headers.get('token') is not None:
        user = get_guser_by_token(request.headers.get('token'))
    elif 'token' in request.cookies:
        user = get_guser_by_token(request.cookies['token'])
    elif 'token' in request.data:
        user = get_guser_by_token(request.data['token'])
    return user

def get_guser_by_token(token):
    try:
        jwt_auth = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms='HS256')
        if 'granted_user_id' in jwt_auth and jwt_auth['granted_user_id'] != 0:
            guser = GrantAccessUsers.query.get(jwt_auth['granted_user_id'])
            return guser
    except Exception as e:
        return None

def get_user_by_token(token):
    try:
        jwt_auth = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms='HS256')
        if 'granted_user_id' in jwt_auth and jwt_auth['granted_user_id'] != 0:
            user = User.query.get(jwt_auth['id'])
            guser = GrantAccessUsers.query.get(jwt_auth['granted_user_id'])
            guser.last_login_time = datetime.datetime.now()
            db.session.merge(guser)
            db.session.commit()
            return user
        elif 'id' in jwt_auth:
            user = User.query.get(jwt_auth['id'])
            user.last_login_time = datetime.datetime.now()
            db.session.merge(user)
            db.session.commit()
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


def get_token_from_data(id, email, granted_user_id=0):
    return jwt.encode({'id': id, 'email': email, 'granted_user_id': granted_user_id}, app.config['JWT_SECRET_KEY'], algorithm='HS256').decode('utf-8')


def get_data_from_token(token):
    return jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithm='HS256')

def get_product_token_from_data(product_id, user_id):
    return jwt.encode({'product_id': product_id, 'user_id': user_id}, app.config['JWT_SECRET_KEY'], algorithm='HS256').decode('utf-8')


def get_product_data_from_token(token):
    try:
        ret = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithm='HS256')
    except Exception as e:
        return None 
    return ret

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
                        val['value'] = datetime.datetime.strptime(val['value'], '%m/%d/%Y').strftime(
                            "%Y-%m-%d %H:%M:%S.%f")
                    conditions.append(
                        " " + array_advanced[val['column']] + " " + val['condition'] + " '" + val['value'] + "' ")
    return "AND".join(conditions)


def generate_filter_conditions(filter_conds):
    conditions = [" 1=1 "]
    if filter_conds:
        if filter_conds.get('organization_id', None):
            conditions.append(" mo.id = %(organization_id)s ")
        if filter_conds.get('country', None):
            conditions.append(" gr.country = %(country)s ")
        if filter_conds.get('state', None):
            conditions.append(" gr.administrative_area_level_1 = %(state)s ")
        if filter_conds.get('city', None):
            conditions.append(" (gr.city = %(city)s OR " +
                              " (gr.city IS NULL AND gr.administrative_area_level_2 = %(city)s)) ")
        if filter_conds.get('zip', None):
            conditions.append(" gr.postal_code = %(zip)s ")
        if filter_conds.get('new', None):
            conditions.append(" q_all.is_new = %(new)s ")
    return "AND".join(conditions)


def es_query_filter(query, product_id):
    result = {'ids': [], 'authors': []}

    if query:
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


def organizations_function(product_id, sort_field, sort_order, items_per_page, page, query="", filter_conds={}):
    result_authors = es_query_filter(query, product_id)['authors']

    result = {
        "items": [],
        "total": 0,
        "items_per_page": items_per_page,
        "page": page + 1
    }

    filter_additional = ""
    if len(result_authors) > 0:
        filter_additional = " AND ma.id IN (" + ",".join(str(x) for x in [0, *result_authors]) + ") "
    elif query:
        return result

    sql_query = (
        "SELECT DISTINCT count(*) OVER() AS full_count, mo.id as id, count(DISTINCT ma.id) as scientists_count, "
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
        " WHERE pr.products_id = {product_id} {publish_date_cond} {filter_additional} AND {conditions}"
        " GROUP BY mo.id, gr.formatted_address "
        " ORDER BY {sort_field} {sort_order}"
        " LIMIT {items_per_page}"
        " OFFSET {offset}").format(product_id=product_id,
                                   publish_date_cond=app.config['PUBLISH_DATE_COND'],
                                   sort_field=sort_field,
                                   sort_order=sort_order,
                                   items_per_page=items_per_page,
                                   filter_additional=filter_additional,
                                   conditions=generate_filter_conditions(filter_conds),
                                   offset=int(page) * int(items_per_page))
    organizations = db.engine.execute(sql_query, filter_conds)
    data = organizations.fetchall()

    if data:
        result['total'] = data[0].full_count
        result['items'] = [{'id': val.id,
                            'title': val.title,
                            'address': val.address,
                            'scientists_count': val.scientists_count
                            } for val in data]

    return result


def gen_product_authors_query(product_id):
    return ("SELECT DISTINCT md.id, unnest(md.authors) as aid "
            " FROM merged_data AS md"
            " LEFT JOIN product_results AS pr ON merged_data_id = id"
            " WHERE pr.products_id = {product_id} {publish_date_cond}") \
        .format(product_id=product_id, publish_date_cond=app.config['PUBLISH_DATE_COND'])


def get_product_data_and_authors_ids(product_id):
    data = (db.session.query(MergedData, ProductResults)
            .distinct()
            .filter(MergedData.id == ProductResults.merged_data_id)
            .filter(ProductResults.products_id == product_id)
            .filter(MergedData.publish_date != None)
            .with_entities(MergedData.id, MergedData.authors)
            .all())
    return {'ids': [d.id for d in data], 'authors': [a for d in data for a in d.authors]}


"""
SELECT *, count(*) OVER() AS full_count FROM (
    SELECT ma.id as id, ma.first_name as first_name, ma.last_name as last_name, false as is_new, ma.email as email,
    false as is_new, ma.cited as cited_by, MAX(md.publish_date) AS date, array_agg(mo.id) as organizations_ids,
    MIN(CASE WHEN gr.formatted_address IS NULL 
         THEN mo.raw_text
         ELSE CASE WHEN length(mo.organization)::boolean 
                THEN concat(CASE WHEN length(mo.department)::boolean
                             THEN concat(mo.department, ', ', mo.organization)
                             ELSE mo.organization 
                            END, ', ', gr.formatted_address)
                ELSE mo.raw_text
               END 
        END) as postal_address,
    CASE WHEN coauthors.count_co IS NULL THEN 0 ELSE coauthors.count_co END as co_author,
    CASE WHEN correspondents.count_corr IS NULL THEN 0 ELSE correspondents.count_corr END as corr_author
    FROM (SELECT DISTINCT md.id, unnest(md.authors) as aid 
            FROM merged_data AS md
            LEFT JOIN product_results AS pr ON merged_data_id = id
            WHERE pr.products_id = 52 {publish_date_cond}) as da 
    LEFT JOIN merged_data as md ON md.id = da.id
    LEFT JOIN merged_authors AS ma ON ma.id = da.aid
    LEFT JOIN merged_data_author_organizations AS mdao ON mdao.author_id = ma.id AND mdao.data_id = da.id
    LEFT JOIN merged_organizations AS mo ON mo.id = mdao.organization_id
    LEFT JOIN geocoding_results AS gr ON mo.geocoding_result_id = gr.id
    LEFT JOIN (SELECT da.aid as maid, count(da.id) AS count_co FROM (
                 SELECT DISTINCT md.id, unnest(md.authors) as aid
                  FROM merged_data AS md 
                  LEFT JOIN product_results AS pr ON merged_data_id = id 
                  WHERE pr.products_id = 52 {publish_date_cond}) AS da
                WHERE da.aid NOT IN (
                  SELECT UNNEST(md.correspondence) AS corr 
                   FROM product_results AS pr
                   LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id
                   WHERE pr.products_id = 52 {publish_date_cond})
                GROUP BY maid) AS coauthors ON coauthors.maid = ma.id 
    LEFT JOIN (SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count
                FROM product_results AS pr 
                LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id 
                WHERE pr.products_id = 52 {publish_date_cond} 
                GROUP BY corr) as correspondents ON correspondents.corr = ma.id
    WHERE ma.id IN (0,44422,44356,44611,44610,44495,44734,28308,44559,44560,44561,44347,44348,44349,44498,44356,44499,44440,44441,44442,44287,44288,44289,44528,44590,44591,44465,44642,44643,44367,44368,44369,44636,44637,44638,44190,44191,44192,3807,44325,44326,28355,44466,44467,44615,44616,44617,44728,44729,44730,30628,44723,44724,44187,44188,44189,44387,44388,44389,7989,44705,44706,44530,44531,44532,44231,44232,44233,44213,44214,44215,33268,44721,44722,44478,44479,44480,44469,44470,44471,44355,44356,44357,44384,44385,44386,44285,3902,44286,35353,44319,44318,44700,44701,44702,44423,44424,44425,3787,44324,44323,44264,44265,44266,44556,44557,44558,44527,44528,44529,44361,44362,44363,44652,44506,44653,44341,44342,44343,44592,44594,44607,44434,44435,44436,44719,32625,44720,44679,44680,44681,44486,44554,28308,44555,44347,44457,44458,44543,44427,36692,44634,44635,23365,44598,44599,44600,44199,44429,44390,44430,44592,44593,44594,44414,44659,44660,44691,44692,44693,44601,44602,44603,32902,32903,32904,44685,44686,44687,44585,44586,44278,44279,44280,44209,44210,44197,44452,44453,44454,44426,44228,44229,44230,44224,44256,44222,2872,2864,44512,44513,2870,44270,44271,44272,44644,44645,44646,44463,44464,44465,44546,44547,44709,44710,44711,44682,44683,44684,44309,44310,44311,44619,22388,44620,44572,32902,44573,44407,44408,44409,44416,44417,44418,44338,44339,44340,44330,44331,44332,44344,44345,44346,44222,44223,44224,44240,44241,44242,44449,44450,44451,44419,44420,44302,44303,44304,44219,44220,44221,44482,44632,44633,44291,44292,44293,44196,44197,44198,44281,44505,44506,44507,44350,44351,44352,44717,44718,32625,44574,44575,44576,44421,44536,44537,44538,38047,38045,43134,43047,44475,44476,44539,36827,36828,36829,44216,44217,44218,44472,44473,44474,44197,44608,44609,44394,44395,44270,44492,44703,44704,44632,44670,44671,44672,44673,44674,44675,44483,44484,44485,44249,44250,44251,15245,15246,15247,15248,15249,15250,15251,15252,15253,15254,44398,44399,44400,30406,30407,30408,6861,36247,40051,40052,44446,44447,44448,44246,44247,44248,44396,44397,26976,44647,44648,44431,44432,44433,44306,44307,44308,44551,44552,44553,25427,44494,44495,44341,44491,44342,44225,44226,44227,44438,44437,20737,44630,44631,44231,44315,44316,44707,44708,44647,44252,44193,44194,44195,44621,44622,44623,44460,44461,44462,44274,44275,44276,44580,44581,44582,44708,44732,44733,44508,31873,36564,44731,44697,44698,44699,44370,44371,44372,44206,44207,44208,44428,44459,44347,44481,44298,44282,44283,44284,44243,44244,44245,17197,44488,44489,44490,44373,44374,44375,44253,44254,44255,44725,44726,44727,44496,44497,44331,44639,44640,44641,44540,44541,44542,44688,44689,44690,44437,44438,44439,44377,44347,44428,44562,3743,44563,44443,44444,44445,44341,44342,44343,44358,44359,44360,44320,44321,44322,44263,28429,44715,44716,44566,44567,44568,44411,44412,44413,44668,44669,17778,44663,44664,7773,44577,44578,44579,44305,44649,44650,44651,44353,44354,44676,44677,44678,44612,44613,44614,44486,44525,44526,29736,44333,44334,42022,44233,44618,44503,44504,6861,40051,44487,44390,44327,44328,44329,44475,44476,44477,44404,44405,44406,44511,44317,44318,44319,44211,44212,44376,44347,44377,44273,44237,44238,44239,44522,44523,44524,44498,44499,44356,44349,44376,44347,44356,44355,44422,44654,44655,44656,44595,44596,44597,44364,44365,44366,44665,44666,44667,44624,44625,44626,44299,44300,44301,44260,44261,44262,44257,44258,44259,44185,44186,378,44627,44628,44629,467,44455,44456,44401,44402,44403,37628,37629,37630,44359,44358,44583,44584,9175,44544,44545,44533,44534,44535,44514,44515,44516,44203,44204,44205,44200,44201,44202,44661,10016,44662,44378,44379,44380,44712,44713,44714,44604,44605,44606,44353,44354,44569,44570,44571,44381,44382,44383,44694,44695,44696,44414,44415,39257,44267,44268,44269,44517,44518,44519,44234,44235,44236,44468,44391,44392,44393,44335,44336,44337,44548,44549,44550,44520,44521,6861,29394,44296,44297,44587,44588,44589,44312,44313,44314,6823,44294,44295,44277,44500,44501,44502,44493,44213,44410,44214,44564,44565,44430) AND md.id IN (0,16088,16087,15930,16144,16062,15954,16035,15902,15996,15924,16077,16105,16020,15962,16103,15865,15945,16008,16091,16141,16139,15864,15969,16131,16050,15887,15875,16138,16014,16010,15957,15968,15923,16101,16129,15986,15944,15909,16061,16034,15882,16049,15960,16109,16064,15952,16085,15994,16137,16122,16022,16096,16060,16002,15881,16055,15988,16102,16081,15868,15992,16030,16078,16112,16126,16082,9436,15989,16124,16075,15920,15873,16000,15987,15886,15903,16042,15915,16106,16007,16057,16133,16123,15937,16093,16069,15978,15982,15950,15947,15897,15953,15884,15891,15999,15983,15934,15879,16043,16017,16100,16016,15927,15867,15921,16038,15955,16136,16070,15984,16052,15893,16053,11276,15877,16011,16086,15972,15911,16028,16130,16118,16120,16018,15898,3549,15974,7922,13176,15998,15896,15973,16107,15993,15936,16059,16031,16027,15885,16019,16099,15939,16132,15900,15866,16095,16004,15907,15917,16073,16143,16039,15913,16142,16128,15963,15871,16003,16015,15931,15922,15892,16025,15964,15901,16140,15926,16033,16104,15942,16054,16125,15995,15991,16063,15997,15976,15959,15941,15908,16135,16067,15980,16117,16115,16072,15935,16108,15956,16121,16089,16048,15948,16092,16037,16023,15970,15904,15946,16012,15977,16041,15940,15874,15965,15916,15890,16047,16079,16066,15985,16110,16080,15961,16116,16097,15933,15906,15905,15863,16098,16001,15975,16032,11661,16074,16056,16051,16044,15870,15869,16114,15966,16134,16083,16119,16068,15967,16127,15981,15910,15958,16045,15888,16009,15971,15949,16058,16046,16094,16084,15929,15919,16076,16013,15938,15928,15918,16036,16029,15979,15880,16065,15914)
     AND 1=1 {publish_date_cond}
    GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited, co_author, corr_author
    ORDER BY cited_by DESC) AS rq
    WHERE  1=1  LIMIT 100 OFFSET 0
"""


def scientists_function(product_id, sort_field, sort_order, items_per_page, page, query="", filter_conds={}):
    array_advanced = {"Date": "date",
                      "Co-author": "co_author",
                      "Cited by": "cited_by",
                      "Corr. author": "corr_author"
                      }
    if query or len(filter_conds) > 0:
        target_ids = es_query_filter(query, product_id)  # if query else get_product_data_and_authors_ids(product_id)
        query_all_condition = "1=1"
        if len(target_ids['authors']):
            query_all_condition = "ma.id IN ({}) AND md.id IN ({})".format(
                ",".join(str(id) for id in [0, *target_ids['authors']]),
                ",".join(str(id) for id in [0, *target_ids['ids']]))
        elif query:
            query_all_condition = "LOWER(ma.last_name) LIKE '%%{}%%'".format(query)

        query_coauthors = ("SELECT da.aid as maid, count(da.id) AS count_co"
                           " FROM ({product_authors_query}) AS da"
                           " WHERE da.aid NOT IN (SELECT UNNEST(md.correspondence) AS corr"
                           "                      FROM product_results AS pr "
                           "                      LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id"
                           "                      WHERE pr.products_id = {product_id} {publish_date_cond})"
                           " GROUP BY maid").format(product_authors_query=gen_product_authors_query(product_id),
                                                    product_id=product_id,
                                                    publish_date_cond=app.config['PUBLISH_DATE_COND'])

        query_corresp = ("SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count_corr"
                         " FROM product_results AS pr"
                         " LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id"
                         " WHERE pr.products_id = {product_id} {publish_date_cond}"
                         " GROUP BY corr").format(product_id=product_id, publish_date_cond=app.config['PUBLISH_DATE_COND'])

        result_query = ("SELECT ma.id as id, ma.first_name as first_name, ma.last_name as last_name, false as is_new,"
                        " ma.email as email, ma.cited as cited_by, MAX(md.publish_date) AS date,"
                        " (ma.email IS NOT NULL AND (ma.email_check_result IS NULL OR ma.email_set_by_user IS NOT NULL "
                        "  OR (mod(ma.email_check_result, 100) > {good_deliverability_value} "
                        "   AND (ma.email_match_value >= {min_email_match_value} "
                        "    OR email_variants IS NULL)))) AS show_email,"
                        " length(email_variants::text) > 3 AS has_variants,"
                        " array_agg(mo.id) as organizations_ids, "
                        "  MIN(CASE WHEN gr.formatted_address IS NULL THEN mo.raw_text ELSE "
                        "   CASE WHEN length(mo.organization)::boolean THEN "
                        "    concat(CASE WHEN length(mo.department)::boolean THEN concat(mo.department, ', ', mo.organization)"
                        "    ELSE mo.organization END, ', ', gr.formatted_address) ELSE mo.raw_text END END) as postal_address,"
                        "  CASE WHEN coauthors.count_co IS NULL THEN 0 ELSE coauthors.count_co END as co_author,"
                        "  CASE WHEN correspondents.count_corr IS NULL THEN 0 ELSE correspondents.count_corr END as corr_author"
                        " FROM ({product_authors_query}) as da"
                        " LEFT JOIN merged_data as md ON md.id = da.id "
                        " LEFT JOIN merged_authors AS ma ON ma.id = da.aid"
                        " LEFT JOIN merged_data_author_organizations AS mdao ON mdao.author_id = ma.id"
                        "  AND mdao.data_id = da.id"
                        " LEFT JOIN merged_organizations AS mo ON mo.id = mdao.organization_id"
                        " LEFT JOIN geocoding_results AS gr ON mo.geocoding_result_id = gr.id"
                        " LEFT JOIN ({query_coauthors}) AS coauthors ON coauthors.maid = ma.id"
                        " LEFT JOIN ({query_corresp}) as correspondents ON correspondents.corr = ma.id"
                        " WHERE {query_all_condition} AND {conditions} {publish_date_cond}"
                        " GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited, co_author, corr_author"
                        " ORDER BY {sort_field} {sort_order}").format(
            product_authors_query=gen_product_authors_query(product_id),
            data_ids=target_ids['ids'],
            query_coauthors=query_coauthors,
            query_corresp=query_corresp,
            query_all_condition=query_all_condition,
            authors_ids=target_ids['authors'],
            conditions=generate_filter_conditions(filter_conds),
            publish_date_cond=app.config['PUBLISH_DATE_COND'],
            sort_field=sort_field,
            sort_order=sort_order,
            min_email_match_value=app.config['MIN_EMAIL_MATCH_VALUE'],
            good_deliverability_value=app.config['GOOD_DELIVERABILITY_VALUE']
        )

        result_query_for_filter_by_corr_and_co = (
            "SELECT *, count(*) OVER() AS full_count FROM ({result_query}) AS rq WHERE {conditions}"
            " LIMIT {items_per_page}"
            " OFFSET {offset}").format(
            result_query=result_query,
            conditions=generate_filter_conditions_advanced(filter_conds, array_advanced),
            items_per_page=items_per_page,
            offset=int(page) * int(items_per_page)
        )
        data = db.engine.execute(result_query_for_filter_by_corr_and_co, filter_conds)
       
    else:
        result_query = ("SELECT ma.id as id, ma.first_name as first_name, ma.last_name as last_name, false as is_new,"
                        " ma.email as email, ma.cited as cited_by, aa.max_publish_date AS date,"
                        " (ma.email IS NOT NULL AND (ma.email_check_result IS NULL OR ma.email_set_by_user IS NOT NULL "
                        "  OR (mod(ma.email_check_result, 100) > {good_deliverability_value} "
                        "   AND (ma.email_match_value >= {min_email_match_value} "
                        "    OR email_variants IS NULL)))) AS show_email, "
                        " length(email_variants::text) > 3 AS has_variants, "
                        " aa.organizations_ids as organizations_ids, "
                        "  aa.postal_address as postal_address,"
                        "  aa.co_author_count as co_author,"
                        " aa.corr_author_count corr_author,"
                        " count(*) OVER() AS full_count"
                        " FROM  aggregates_authors as aa"
                        " LEFT JOIN merged_authors AS ma ON ma.id = aa.author_id"
                        " WHERE aa.product_id = {product_id}"
                        " ORDER BY {sort_field} {sort_order}"
                        " LIMIT {items_per_page}"
                        " OFFSET {offset}").format(
            product_id=product_id,
            sort_field=sort_field,
            sort_order=sort_order,
            items_per_page=items_per_page,
            offset=int(page) * int(items_per_page),
            min_email_match_value=app.config['MIN_EMAIL_MATCH_VALUE'],
            good_deliverability_value=app.config['GOOD_DELIVERABILITY_VALUE']
        )
        data = db.engine.execute(result_query)

    data = data.fetchall()
    result = {
        "items": [{'id': val.id,
                   'first_name': val.first_name,
                   'last_name': val.last_name,
                   'email': val.email,
                   'show_email': val.show_email,
                   'has_variants': val.has_variants,
                   'is_new': val.is_new,
                   'cited_by': val.cited_by,
                   'postal_address': val.postal_address,
                   'date': val.date,
                   'organizations_ids': val.organizations_ids,
                   'corr_author': val.corr_author,
                   'co_author': val.co_author
                   } for val in data],
        "total": data[0].full_count if data else 0,
        "items_per_page": items_per_page,
        "page": page + 1
    }

    return result


def references_function(product_id, sort_field, sort_order, items_per_page, page, query=""):
    result_refs = es_query_filter(query, product_id)['ids']

    result = {
        "items": [],
        "total": 0,
        "items_per_page": items_per_page,
        "page": page + 1
    }

    query_condition = "1 = 1"
    if len(result_refs) > 0:
        query_condition = "md.id IN  ({})".format(",".join(str(id) for id in [0, *result_refs]))
    # elif query:
    #    query_condition = "LOWER(title) LIKE '%%{}%%'".format(query)
    elif query:
        return result

    null_date = '1900-01-01'  # '2099-01-01' if sort_order == 'ASC' else '1900-01-01'
    sql_query = (
        "SELECT  DISTINCT count(*) OVER() AS full_count, md.id, citations,"
        " CASE WHEN publish_date IS NULL THEN '{null_date}' ELSE publish_date END as date,"
        "  md.title, md.url, md.journal, false as is_new, pr.enabled as enabled"
        # ", 0 AS if_value "
        ", MAX(CASE WHEN jr.if_sjr IS NULL THEN '0' ELSE REPLACE(jr.if_sjr, ',', '.') END) as if_value"
        " FROM merged_data AS md"
        " LEFT JOIN product_results AS pr ON md.id = pr.merged_data_id"
        " LEFT JOIN journals AS jr ON jr.title_lower = md.journal_lower"
        " WHERE pr.products_id = {product_id} {publish_date_cond}"
        "  AND {query_condition}"
        " GROUP BY md.id, pr.enabled"
        " ORDER BY {sort_field} {sort_order}"
        " LIMIT {items_per_page}"
        " OFFSET {offset}").format(
        null_date=null_date,
        product_id=product_id,
        publish_date_cond=app.config['PUBLISH_DATE_COND'],
        query_condition=query_condition,
        sort_field=sort_field,
        sort_order=sort_order,
        items_per_page=items_per_page,
        offset=int(page) * int(items_per_page))

    references = db.engine.execute(sql_query)
    data = references.fetchall()

    if data:
        result['total'] = data[0].full_count
        result['items'] = [{'id': val.id,
                            'citations': val.citations,
                            'date': val.date if datetime.datetime(1920, 1, 1) < val.date < datetime.datetime.now() +
                                                datetime.timedelta(days=600) else 'unknown',
                            'title': val.title,
                            'url': val.url,
                            'is_new': val.is_new,
                            'enabled': val.enabled,
                            'journal': val.journal,
                            'if': val.if_value
                            } for val in data]
    return result


class ObjectView(object):
    def __init__(self, d):
        self.__dict__ = d

    def __getitem__(self, item):
        return getattr(self, item)


def get_entities_counts(products_ids, es_filter=None):
    if es_filter:
        sql_query = ("SELECT products_id, count(DISTINCT merged_data_id) as references_count,"
                     "  count(DISTINCT md.aid) as scientists_count,"
                     "  count(DISTINCT dao.organization_id) as organizations_count"
                     " FROM product_results as pr"
                     " LEFT JOIN (SELECT id, unnest(authors) as aid FROM merged_data as md"
                     "             WHERE 1=1 {publish_date_cond}) as md"
                     "  ON md.id = pr.merged_data_id AND products_id IN ({products_ids})"
                     " LEFT JOIN merged_data_author_organizations AS dao"
                     "  ON md.aid = dao.author_id AND md.id = dao.data_id"
                     " WHERE products_id IN ({products_ids}) AND {filter_conditions}"
                     " GROUP BY products_id").format(
            publish_date_cond=app.config['PUBLISH_DATE_COND'],
            products_ids=','.join(str(id) for id in [0, *products_ids]),
            filter_conditions=('md.id IN ({ids})'.format(ids=','.join(str(id) for id in [0, *es_filter['ids']]))
                               if es_filter else '1=1')
        )
    else:
        sql_query = ("SELECT p.id as products_id, p.count_refs as references_count, "
                     "  p.count_orgs as organizations_count, "
                     "  p.count_end_users as scientists_count"
                     " FROM products as p"
                     " WHERE p.id IN ({products_ids})").format(
            products_ids=','.join(str(id) for id in [0, *products_ids])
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
    CITY = 3, case([(GeocodingResults.city != None, GeocodingResults.city)],
                   else_=GeocodingResults.administrative_area_level_2).label('city')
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
    NUMBER_OF_SCIENTISTS = 2, func.count(MergedDataAuthorOrganizations.author_id.distinct()).label('scientists_count')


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
                .with_entities(Plan.id, case([(
                                      Plan.id == 23, StripeSubscription.count_products_demo)],
                                      else_=Plan.products).label('products'), Plan.title, Plan.price, Plan.discount, Plan.is_yearly)
                .all())
        if plan:
            return plan[0]
    return None


def format_user_info(auth_user: User, granted_user_id = 0) -> dict:
    token = get_token_from_data(auth_user.id, auth_user.email, granted_user_id)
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
            "discount": plan.discount,
            "yearly": plan.is_yearly,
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


def prepare_product_info(product, product_settings, counts, user_id = None):
    return {"id": hashids.encode(product.id),
            "enabled": product.enabled,
            "title": product.title,
            "aliases": product.aliases,
            "links": product.links,
            "token": get_product_token_from_data(product.id, user_id) if user_id else '',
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
                "crawls_count": product.crawls_count,
                "crawls_finished": product.crawls_count >= app.config['MIN_CRAWLS_COUNT'],
                "error": product.error
            }
            }


def clear_cache(pattern):
    redis_client.eval('''return redis.call('del', 'fakekey', unpack(redis.call('keys', ARGV[1])))''', 0,
                      '{}{}'.format(app.config['CACHE_CONFIG']['CACHE_KEY_PREFIX'], pattern))


def rename_select_keys(dictionary: dict, keys: dict) -> dict:
    return {(newkey or key): dictionary.get(key, None) for key, newkey in keys.items() if key in dictionary.keys()}


def check_name_email_match_value(first_name, last_name, email):
    email_parts = email.lower().split('@')
    email_name = re.sub(r'[\W\d]', '', email_parts[0] if email_parts else email)
    fullname = re.sub(r'[\W\s]', '', (first_name + last_name).lower())
    shortname = re.sub(r'[\W\s]', '', ((first_name[0] if first_name else '') + last_name).lower())
    return \
        max(SequenceMatcher(None, fullname, email_name).find_longest_match(0, len(fullname), 0, len(email_name)).size,
            SequenceMatcher(None, shortname, email_name).find_longest_match(0, len(shortname), 0, len(email_name)).size)


def gen_email_validation_model(author: MergedAuthor, result):
    email_validation = EmailValidation(merged_authors_id=author.id, email=author.email)
    for key, value in rename_select_keys(result, {
        'validated?': 'is_validated',
        'canonical': False,
        'mailbox': False,
        'domain': False,
        'ns?': 'has_ns',
        'mx?': 'has_mx',
        'spf?': 'has_spf',
        'gibberish': False,
        'disposable?': 'is_disposable',
        'validity': False,
        'deliverability': False,
        'error': False}).items():
        setattr(email_validation, key, value)
    return email_validation
