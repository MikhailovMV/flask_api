from elasticsearch import Elasticsearch

es = Elasticsearch(['es.labratfinder.com:80'])


#res = es.get(index="first-index", doc_type='reference', id=4)
#print(res['_source'])


res = es.search(index="first-index", body={
												"query": {
												"multi_match" : {
													"query" : "glutamate neurotransmission",
													"fields" : [ "title", 
																 "abstract", 
																 "keywords", 
																 "journal", 
																 "body"
																 ]
												}
												}
												})
print("Got %d Hits:" % res['hits']['total'])
result_authors = []
result_refs = []
for hit in res['hits']['hits']:
	print(hit["_source"]["id"])
	print(hit["_source"]["authors"])
	result_refs.append(hit["_source"]["id"])
	result_authors= list(set(result_authors) | set(hit["_source"]["authors"]))
	print(result_refs)
	print (result_authors)
