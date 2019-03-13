import os
import hashlib, re, jwt
from flask import request, make_response
from flask_api import FlaskAPI
from tomograph_db_models.models import *
import smtplib as smtp
from flask_cors import CORS
from flask_migrate import Migrate, upgrade
from elasticsearch import Elasticsearch

es = Elasticsearch(['es.labratfinder.com:80'])
app = FlaskAPI(__name__)
app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))
CORS(app)
db.init_app(app)

with app.app_context():
    migrate = Migrate(app, db)
    upgrade(directory=os.path.join('.', 'migrations'))


def parseint(string):
    return int("".join([x for x in string if x.isdigit()]))


def send_mail(dest_email, subject, email_text):
    email = app.config['EMAIL_FROM']
    password = app.config['PASSWORD_EMAIL_FROM']
    message = 'From: {}\nTo: {}\nSubject: {}\n\n{}'.format(email, dest_email, subject, email_text)
    server = smtp.SMTP_SSL(app.config['SMTP_SERVER'])
    server.set_debuglevel(1)
    server.ehlo(email)
    server.login(email, password)
    server.sendmail(email, dest_email, message)
    server.quit()


def password_encode(password):
    return hashlib.md5(password.encode('utf-8')).hexdigest()


def get_user_by_token(token):
    try:
        jwt_auth = jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithm='HS256')
        if 'id' in jwt_auth:
            user = User.query.get(jwt_auth['id'])
            return user
    except Exception as e:
        return None


def auth_token():
    user = None
    if request.headers.get('token') is not None:
        user = get_user_by_token(request.headers.get('token'))
    elif 'token' in request.cookies:
        user = get_user_by_token(request.cookies['token'])
    elif 'token' in request.data:
        user = get_user_by_token(request.data['token'])
    return user


def result_response(result, error, token=None, logout=False):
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
    return Response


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

def generate_filter_conditions(filter, array_advanced):
    conditions = [" 1=1 "]
    if filter:
        if filter['country'] is not None:
            conditions.append(" mo.country = '" + filter['country'] + "' ")
        if filter['state'] is not None:
            conditions.append(" mo.country = '" + filter['state'] + "' ")
        if filter['city'] is not None:
            conditions.append(" mo.city = '" + filter['city'] + "' ")
        if filter['zip'] is not None:
            conditions.append(" mo.postcode = '" + filter['zip'] + "' ")
        if filter['new'] is not None:
            conditions.append(" q_all.is_new = " + str(filter['new']) + " ")
        if filter['advanced'] is not None:
            for val in filter['advanced']:
                if val['column'] != "":
                    conditions.append(
                        " " + array_advanced[val['column']] + " " + val['condition'] + " " + val['value'] + " ")
    return "AND".join(conditions)

def organizations_function_count(product_id):
    query = "SELECT count (*) FROM merged_organizations as mo LEFT JOIN merged_data_author_organizations AS mdao ON mo.id = mdao.organization_id LEFT JOIN merged_authors AS ma  ON  ma.id = mdao.author_id LEFT JOIN merged_data AS md ON mdao.data_id = md.id LEFT JOIN product_results AS pr ON pr.merged_data_id = md.id WHERE pr.products_id =  " + str(
        product_id) + " GROUP BY mo.id"
    organizations = db.engine.execute(query)
    organizations_data = organizations.fetchall()
    return len(organizations_data)


def organizations_function(product_id, sort_field, sort_order, items_per_page, page):
    query = (
        "SELECT mo.id as id, count(DISTINCT ma.id) as scientists_count, "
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
        " WHERE pr.products_id = {product_id} "
        " GROUP BY mo.id, gr.formatted_address "
        " ORDER BY {sort_field} {sort_order}"
        " LIMIT {items_per_page} "
        " OFFSET {offset}").format(product_id=product_id,
                                   sort_field=sort_field,
                                   sort_order=sort_order,
                                   items_per_page=items_per_page,
                                   offset=int(page) * int(items_per_page))
    organizations = db.engine.execute(query)
    data = organizations.fetchall()
    return data


def scientists_function_count(product_id, query="", filter=None):
    array_advanced = {"Date": "q_all.date",
                      "Co-author": "coauthors.count_co",
                      "Cited by": "q_all.cited_by",
                      "Corr. author": "correspondents.count_corr"
                      }
    query_all = "SELECT DISTINCT ma.id as id, ma.first_name as first_name, ma.last_name as last_name, ma.email as email, false as is_new, ma.cited as cited_by, MIN(md.created_at) as date FROM merged_authors AS ma LEFT JOIN merged_data AS md ON array[ma.id] <@ md.authors LEFT JOIN product_results as pr ON md.id = pr.merged_data_id WHERE pr.products_id = " + str(
        product_id) + " AND (LOWER(first_name) LIKE '%%" + str(query) + "%%' OR  LOWER(last_name) LIKE '%%" + str(
        query) + "%%')  GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited "
    query_coauthors = "SELECT  ma.id as maid, count(md.id) AS count_co FROM merged_data AS md  LEFT JOIN merged_data_author_organizations AS mdao ON md.id = mdao.data_id LEFT JOIN merged_authors AS ma ON ma.id = mdao.author_id WHERE ma.id NOT IN (SELECT UNNEST(md.correspondence)  AS corr FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + ") AND ma.id IN( SELECT UNNEST(md.authors)  AS author FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + ")  GROUP BY maid"
    query_corresp = "SELECT corrs.corr as corr, corrs.count as count_corr FROM (SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + " GROUP BY corr) AS corrs GROUP BY corrs.corr, corrs.count"
    result_query = "SELECT q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by, q_all.date, array_agg(mo.id) as organizations_ids, MIN(mo.formatted_address) as postal_address,  CASE WHEN coauthors.count_co IS NULL THEN 0  ELSE coauthors.count_co END  as co_author, CASE WHEN correspondents.count_corr IS NULL THEN 0  ELSE correspondents.count_corr END  as corr_author FROM (" + query_all + ") as q_all LEFT JOIN merged_data_author_organizations AS mdao ON mdao.author_id = q_all.id LEFT JOIN merged_organizations AS mo ON mo.id = mdao.organization_id LEFT JOIN (" + query_coauthors + ") AS coauthors ON coauthors.maid = q_all.id LEFT JOIN (" + query_corresp + ") as correspondents ON correspondents.corr = q_all.id GROUP BY q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by, q_all.date, co_author, corr_author "
    if filter:
        conditions = [" 1=1 "]
        if filter['country'] is not None:
            conditions.append(" mo.country = '" + filter['country'] + "' ")
        if filter['state'] is not None:
            conditions.append(" mo.country = '" + filter['state'] + "' ")
        if filter['city'] is not None:
            conditions.append(" mo.city = '" + filter['city'] + "' ")
        if filter['zip'] is not None:
            conditions.append(" mo.postcode = '" + filter['zip'] + "' ")
        if filter['new'] is not None:
            conditions.append(" q_all.is_new = " + str(filter['new']) + " ")
        if filter['advanced'] is not None:
            print(filter['advanced'])
            for val in filter['advanced']:
                if val['column'] != "":
                    conditions.append(
                        " " + array_advanced[val['column']] + " " + val['condition'] + " " + val['value'] + " ")

        result_query = "SELECT q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by, q_all.date, array_agg(mo.id) as organizations_ids, MIN(mo.formatted_address) as postal_address,  CASE WHEN coauthors.count_co IS NULL THEN 0  ELSE coauthors.count_co END  as co_author, CASE WHEN correspondents.count_corr IS NULL THEN 0  ELSE correspondents.count_corr END  as corr_author FROM (" + query_all + ") as q_all LEFT JOIN merged_data_author_organizations AS mdao ON mdao.author_id = q_all.id LEFT JOIN merged_organizations AS mo ON mo.id = mdao.organization_id LEFT JOIN (" + query_coauthors + ") AS coauthors ON coauthors.maid = q_all.id LEFT JOIN (" + query_corresp + ") as correspondents ON correspondents.corr = q_all.id WHERE " + "AND".join(
            conditions) + " GROUP BY q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by, q_all.date, co_author, corr_author "
    all_scientist = db.engine.execute(result_query)
    all_scientist = all_scientist.fetchall()
    return len(all_scientist)


def scientists_function(product_id, sort_field, sort_order, items_per_page, page, query="", filter=None):
    array_advanced = {"Date": "q_all.date",
                      "Co-author": "coauthors.count_co",
                      "Cited by": "q_all.cited_by",
                      "Corr. author": "correspondents.count_corr"
                      }

    result_authors = []
    if query != "":
        res = es.search(index="first-index", body={
            "query": {
                "multi_match": {
                    "query": query,
                    "fields": ["title",
                               "abstract",
                               "keywords",
                               "journal",
                               "body"
                               ]
                }
            }
        })

        for hit in res['hits']['hits']:
            result_authors = list(set(result_authors) | set(hit["_source"]["authors"]))

    if len(result_authors) > 0:
        query_all = ("SELECT DISTINCT ma.id as id, ma.first_name as first_name, ma.last_name as last_name,"
                     "  ma.email as email, false as is_new, ma.cited as cited_by, MIN(md.created_at) as date"
                     " FROM merged_authors AS ma"
                     " LEFT JOIN merged_data AS md ON array[ma.id] <@ md.authors"
                     " LEFT JOIN product_results as pr ON md.id = pr.merged_data_id"
                     " WHERE ma.id IN ({result_authors})"
                     " GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited ").format(
            result_authors=",".join(result_authors))
    else:
        query_all = "SELECT DISTINCT ma.id as id, ma.first_name as first_name, ma.last_name as last_name, ma.email as email, false as is_new, ma.cited as cited_by, MIN(md.created_at) as date FROM merged_authors AS ma LEFT JOIN merged_data AS md ON array[ma.id] <@ md.authors LEFT JOIN product_results as pr ON md.id = pr.merged_data_id WHERE pr.products_id = " + str(
            product_id) + " AND (LOWER(first_name) LIKE '%%" + str(query) + "%%' OR  LOWER(last_name) LIKE '%%" + str(
            query) + "%%')  GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited "

    query_coauthors = "SELECT  ma.id as maid, count(md.id) AS count_co FROM merged_data AS md  LEFT JOIN merged_data_author_organizations AS mdao ON md.id = mdao.data_id LEFT JOIN merged_authors AS ma ON ma.id = mdao.author_id WHERE ma.id NOT IN (SELECT UNNEST(md.correspondence)  AS corr FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + ") AND ma.id IN( SELECT UNNEST(md.authors)  AS author FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + ")  GROUP BY maid"

    query_corresp = "SELECT corrs.corr as corr, corrs.count as count_corr FROM (SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + " GROUP BY corr) AS corrs GROUP BY corrs.corr, corrs.count"

    result_query = ("SELECT q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by, "
                    "  q_all.date, array_agg(mo.id) as organizations_ids, "
                    "  MIN(CASE WHEN gr.formatted_address IS NULL THEN mo.raw_text ELSE "
                    "   CASE WHEN length(mo.organization)::boolean THEN "
                    "    concat(CASE WHEN length(mo.department)::boolean THEN concat(mo.department, ', ', mo.organization) "
                    "    ELSE mo.organization END, ', ', gr.formatted_address) ELSE mo.raw_text END END) as postal_address,"
                    "  CASE WHEN coauthors.count_co IS NULL THEN 0 ELSE coauthors.count_co END  as co_author,"
                    "  CASE WHEN correspondents.count_corr IS NULL THEN 0 ELSE correspondents.count_corr END as corr_author"
                    " FROM ({query_all}) as q_all "
                    " LEFT JOIN merged_data_author_organizations AS mdao ON mdao.author_id = q_all.id"
                    " LEFT JOIN merged_organizations AS mo ON mo.id = mdao.organization_id"
                    " LEFT JOIN geocoding_results AS gr ON mo.geocoding_result_id = gr.id"
                    " LEFT JOIN ({query_coauthors}) AS coauthors ON coauthors.maid = q_all.id"
                    " LEFT JOIN ({query_corresp}) as correspondents ON correspondents.corr = q_all.id"
                    " WHERE {conditions}" +
                    " GROUP BY q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by,"
                    "  q_all.date, co_author, corr_author"
                    " ORDER BY {sort_field} {sort_order}"
                    " LIMIT {items_per_page}"
                    " OFFSET {offset}").format(
        query_all=query_all,
        query_coauthors=query_coauthors,
        query_corresp=query_corresp,
        conditions=generate_filter_conditions(filter, array_advanced),
        sort_field=sort_field,
        sort_order=sort_order,
        items_per_page=items_per_page,
        offset=int(page) * int(items_per_page)
    )

    all_scientist = db.engine.execute(result_query)
    all_scientist = all_scientist.fetchall()
    return all_scientist


def references_function(product_id, sort_field, sort_order, items_per_page, page, query=""):
    result_refs = []
    if query != "":
        res = es.search(index="first-index", body={
            "query": {
                "multi_match": {
                    "query": query,
                    "fields": ["title",
                               "abstract",
                               "keywords",
                               "journal",
                               "body"
                               ]
                }
            }
        })

        for hit in res['hits']['hits']:
            result_refs.append(hit["_source"]["id"])

    if len(result_refs) > 0:
        query = "SELECT id, citations, publish_date as date, title, url, journal, false as is_new, pr.enabled as enabled FROM merged_data AS md LEFT JOIN product_results AS pr ON md.id = pr.merged_data_id WHERE md.id IN  ( " + ",".join(
            str(x) for x in result_refs) + " ) ORDER BY " + sort_field + " " + sort_order + " LIMIT " + str(
            items_per_page) + " OFFSET " + str(int(page) * int(items_per_page))
    else:
        query = "SELECT id, citations, publish_date as date, title, url, journal, false as is_new, pr.enabled as enabled FROM merged_data AS md LEFT JOIN product_results AS pr ON md.id = pr.merged_data_id WHERE md.id IN (SELECT merged_data_id FROM product_results WHERE products_id = " + str(
            product_id) + " )  AND (LOWER(title) LIKE '%%" + str(query) + "%%' OR  LOWER(journal) LIKE '%%" + str(
            query) + "%%') ORDER BY " + sort_field + " " + sort_order + " LIMIT " + str(
            items_per_page) + " OFFSET " + str(int(page) * int(items_per_page))
    references = db.engine.execute(query)
    data = references.fetchall()
    return data


def references_function_count(product_id, query=""):
    result_refs = []
    if query != "":
        res = es.search(index="first-index", body={
            "query": {
                "multi_match": {
                    "query": query,
                    "fields": ["title",
                               "abstract",
                               "keywords",
                               "journal",
                               "body"
                               ]
                }
            }
        })

        for hit in res['hits']['hits']:
            result_refs.append(hit["_source"]["id"])

    if len(result_refs) > 0:
        query = "SELECT id, citations, publish_date as date, title, url, journal, false as is_new, pr.enabled as enabled FROM merged_data AS md LEFT JOIN product_results AS pr ON md.id = pr.merged_data_id WHERE md.id IN  ( " + ",".join(
            str(x) for x in result_refs) + " ) "
    else:
        query = "SELECT id, citations, publish_date as date, title, url, journal, false as is_new, pr.enabled as enabled FROM merged_data AS md LEFT JOIN product_results AS pr ON md.id = pr.merged_data_id WHERE md.id IN (SELECT merged_data_id FROM product_results WHERE products_id = " + str(
            product_id) + ") AND (LOWER(title) LIKE '%%" + str(query) + "%%' OR  LOWER(journal) LIKE '%%" + str(
            query) + "%%')"
    references = db.engine.execute(query)
    data = references.fetchall()
    return len(data)


def scientists_in_organization_function(product_id, organization_id, sort_field, sort_order, items_per_page, page):
    query_all = "SELECT DISTINCT ma.id as id, ma.first_name as first_name, ma.last_name as last_name, ma.email as email, false as is_new, ma.cited as cited_by, MIN(md.created_at) as date FROM merged_authors AS ma LEFT JOIN merged_data AS md ON array[ma.id] <@ md.authors LEFT JOIN product_results as pr ON md.id = pr.merged_data_id WHERE pr.products_id = " + str(
        product_id) + "  GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited "

    query_coauthors = "SELECT  ma.id as maid, count(md.id) AS count_co FROM merged_data AS md  LEFT JOIN merged_data_author_organizations AS mdao ON md.id = mdao.data_id LEFT JOIN merged_authors AS ma ON ma.id = mdao.author_id WHERE ma.id NOT IN (SELECT UNNEST(md.correspondence)  AS corr FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + ") AND ma.id IN( SELECT UNNEST(md.authors)  AS author FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + ")  GROUP BY maid"

    query_corresp = "SELECT corrs.corr as corr, corrs.count as count_corr FROM (SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + " GROUP BY corr) AS corrs GROUP BY corrs.corr, corrs.count"

    result_query = "SELECT q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by, q_all.date, array_agg(mo.id) as organizations_ids, MIN(mo.formatted_address) as postal_address, CASE WHEN coauthors.count_co IS NULL THEN 0  ELSE coauthors.count_co END as co_author, CASE WHEN correspondents.count_corr IS NULL THEN 0  ELSE correspondents.count_corr END as corr_author FROM (" + query_all + ") as q_all LEFT JOIN merged_data_author_organizations AS mdao ON mdao.author_id = q_all.id LEFT JOIN merged_organizations AS mo ON mo.id = mdao.organization_id LEFT JOIN (" + query_coauthors + ") AS coauthors ON coauthors.maid = q_all.id LEFT JOIN (" + query_corresp + ") as correspondents ON correspondents.corr = q_all.id WHERE mo.id = " + str(
        organization_id) + " GROUP BY q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by, q_all.date, co_author, corr_author ORDER BY " + sort_field + " " + sort_order + " LIMIT " + str(
        items_per_page) + " OFFSET " + str(int(page) * int(items_per_page))

    all_scientist = db.engine.execute(result_query)
    all_scientist = all_scientist.fetchall()
    return all_scientist


def scientists_in_organization_function_count(product_id, organization_id):
    query_all = "SELECT DISTINCT ma.id as id, ma.first_name as first_name, ma.last_name as last_name, ma.email as email, false as is_new, ma.cited as cited_by, MIN(md.created_at) as date FROM merged_authors AS ma LEFT JOIN merged_data AS md ON array[ma.id] <@ md.authors LEFT JOIN product_results as pr ON md.id = pr.merged_data_id WHERE pr.products_id = " + str(
        product_id) + "  GROUP BY ma.id, ma.first_name, ma.last_name, ma.email, ma.cited "

    query_coauthors = "SELECT  ma.id as maid, count(md.id) AS count_co FROM merged_data AS md  LEFT JOIN merged_data_author_organizations AS mdao ON md.id = mdao.data_id LEFT JOIN merged_authors AS ma ON ma.id = mdao.author_id WHERE ma.id NOT IN (SELECT UNNEST(md.correspondence)  AS corr FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + ") AND ma.id IN( SELECT UNNEST(md.authors)  AS author FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + ")  GROUP BY maid"

    query_corresp = "SELECT corrs.corr as corr, corrs.count as count_corr FROM (SELECT UNNEST(md.correspondence) AS corr, count(md.id) AS count FROM product_results AS pr LEFT JOIN merged_data AS md ON pr.merged_data_id = md.id WHERE pr.products_id = " + str(
        product_id) + " GROUP BY corr) AS corrs GROUP BY corrs.corr, corrs.count"

    result_query = "SELECT q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by, q_all.date, array_agg(mo.id) as organizations_ids, MIN(mo.formatted_address) as postal_address, coauthors.count_co as co_author, correspondents.count_corr as corr_author FROM (" + query_all + ") as q_all LEFT JOIN merged_data_author_organizations AS mdao ON mdao.author_id = q_all.id LEFT JOIN merged_organizations AS mo ON mo.id = mdao.organization_id LEFT JOIN (" + query_coauthors + ") AS coauthors ON coauthors.maid = q_all.id LEFT JOIN (" + query_corresp + ") as correspondents ON correspondents.corr = q_all.id WHERE mdao.organization_id = " + str(
        organization_id) + " GROUP BY q_all.id, q_all.first_name, q_all.last_name, q_all.email, q_all.is_new, q_all.cited_by, q_all.date, co_author, corr_author"

    all_scientist = db.engine.execute(result_query)
    all_scientist = all_scientist.fetchall()
    return len(all_scientist)


def merged_data_with_pmc():
    query = "SELECT ma.id, ma.authors, ma.title, ma.abstract, ma.keywords, ma.journal, pd.body FROM merged_data AS ma LEFT JOIN pmc_data AS pd ON ma.pmc_id = pd.id WHERE ma.pmc_id IS NOT NULL"
    data = db.engine.execute(query)
    data = data.fetchall()
    return data
