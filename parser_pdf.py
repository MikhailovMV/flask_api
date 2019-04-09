import urllib
from pathlib import Path

from functions import *

print('Beginning files download...\n')

app.app_context().push()
pdf_urls = merged_data_without_pmc()

for pdf_url in pdf_urls:
    my_file = Path("./parser/" + str(pdf_url['id']) + ".pdf")
    if my_file.exists():
        print("./parser/" + str(pdf_url['id']) + ".pdf is downloaded..\n")
        os.system("python3 ./parser/tet/bind/python/extractor.py './parser/" + str(
            pdf_url['id']) + ".pdf'" + " './parser/" + str(pdf_url['id']) + ".txt'")
    else:
        print("Downloading...")
        print(pdf_url['pdf_url'])
        try:
            proxies = {'http': 'http://149.115.200.184:80'}
            res = urllib.urlopen(pdf_url['pdf_url'], proxies=proxies)
            con = res.read()
            outf = open('./parser/' + str(pdf_url['id']) + '.pdf', 'wb')
            outf.write(con)
            outf.close()
        except Exception as e:
            f = open('./parser/' + str(pdf_url['id']) + '.pdf', 'tw', encoding='utf-8')
            f.close()

print("OK")
