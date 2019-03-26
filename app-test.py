from app import app
import unittest, json

class BasicTestCase(unittest.TestCase):

	def test_index(self):
		tester = app.test_client(self)
		response = tester.get('/', content_type='html/text')
		self.assertEqual(response.status_code, 200)

	def test_signin(self):
		tester = app.test_client(self)
		request = """
					{
						"email": "qwe@ewq.qwe",
						"password": "test123",
						"remember": false
					}
				"""
		response = tester.post('/signin',
		 data=request, 
		 content_type='application/json',  
		 follow_redirects=True)
		answer = json.loads(response.data)
		self.assertEqual(answer['success'], True)

	def test_registration(self):
		tester = app.test_client(self)
		request = """
					{
					    "company": "",
					    "email": "",
					    "password": ""
					}
				"""
		response = tester.post('/registration',
		 data=request, 
		 content_type='application/json',  
		 follow_redirects=True)
		answer = json.loads(response.data)
		self.assertEqual(answer['error']['error_code'], 107)	

	def test_reset_password(self):
		tester = app.test_client(self)
		request = """
					{
					    "email": ""
					}
				"""
		response = tester.post('/reset_password',
		 data=request, 
		 content_type='application/json',  
		 follow_redirects=True)
		answer = json.loads(response.data)
		self.assertEqual(answer['error']['error_code'], 104)	

	



if __name__ == '__main__':
  unittest.main()