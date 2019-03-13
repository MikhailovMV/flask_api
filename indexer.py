from functions import *




app.app_context().push()
references = merged_data_with_pmc()

for ref in references:

	doc = {
		"id": ref.id,
		 "authors": ref.authors, 
		 "title": ref.title, 
		 "abstract": ref.abstract, 
		 "keywords": ref.keywords, 
		 "journal": ref.journal, 
		 "body": json.dumps(ref.body),
		 "timestamp": datetime.now()
		}
	res = es.index(index="first-index", doc_type='reference', id=ref.id, body=doc)

es.indices.refresh(index="first-index")