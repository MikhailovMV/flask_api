import csv
import time

import requests


class PerfectValidationApi(object):
    base_api_url = 'http://email.perfectvalidation.com/api/'
    proxy = None

    def __init__(self, proxy=None, *args, **kwargs):
        self.proxy = proxy
        self.__dict__.update(kwargs)

    def _request(self, endpoint, subpage='', json=True, **kwargs):
        r = requests.get('{}{}'.format(self.base_api_url, endpoint),
                         headers={'Host': 'email.perfectvalidation.com',
                                  'Referer': 'http://email.perfectvalidation.com/{}'.format(subpage)},
                         params=kwargs,
                         proxies={'http': 'http://{}'.format(self.proxy),
                                  'https': 'https://{}'.format(self.proxy)} if self.proxy else None)
        r.raise_for_status()
        return r.json() if json else r.text

    def get_token(self):
        return self._request('token', subpage='bulk')

    def validate_batch(self, emails, wait_time=3):
        print('start validate {} emails'.format(len(emails)))
        token = self.get_token()
        files = {'0': ('emails_{}.csv'.format(token), '\n'.join(emails))}
        r = requests.post('{}{}/{}'.format(self.base_api_url, 'bulk', token),
                          headers={'Host': 'email.perfectvalidation.com',
                                   'Origin': 'http://email.perfectvalidation.com',
                                   'Referer': 'http://email.perfectvalidation.com/bulk'},
                          proxies={'http': 'http://{}'.format(self.proxy),
                                   'https': 'https://{}'.format(self.proxy)} if self.proxy else None,
                          files=files,
                          data={'debug': True})
        r.raise_for_status()
        result = r.json()
        validation_token = result[0]['validation']
        active = True
        print('token/validation_token: {}/{}'.format(token, validation_token))
        while active:
            time.sleep(wait_time)
            result = self._request('validations/{}/{}/'.format(token, validation_token), subpage='bulk')
            active = result['active']
            print('{validated}/{total} emails validated'.format(**result))

        print('validation was successfull:\n'
              'total: {total}\nvalid: {valid}\ndeliverable: {deliverable}\ndisposable: {disposable}\n'
              .format(**result))

        r = self._request('download-all/{}/{}/'.format(token, validation_token), json=False, debug=True)
        reader = csv.reader(r.split('\n'), delimiter=',')
        rows = [row for row in reader]
        keys = [k.lower() for k in rows[0]][1:]
        r = {row[0]: dict(zip(keys, [(v == 'yes' if str(v) in 'yesno' else v) for v in row[1:]]))
             for row in rows[1:] if row}
        return {k: {sk: (float(sv) if sk in ['validity', 'deliverability', 'gibberish'] else sv)
                    for sk, sv in v.items()} for k, v in r.items()}

    def validate_one(self, email):
        if not email:
            return None
        r = self._request('validate/{}/'.format(email), debug=True)
        return {'validated?': True,
                'canonical': r['Parser'].get('mailbox', '') + '@' + r['Parser'].get('domain', ''),
                'mailbox': r['Parser'].get('mailbox', None),
                'domain': r['Parser'].get('domain', None),
                'ns?': bool(r['DNS']['ns']),
                'mx?': bool(r['DNS']['mx']),
                'spf?': bool(r['DNS']['spf']),
                'gibberish': float(r['Gibberish']['gibberish']),
                'disposable?': bool(r['Disposable']['disposable']),
                'validity': float(r['Summary']['validity']),
                'deliverability': float(r['Summary']['deliverability']),
                'smtp_status': int(r.get('SMTP', {}).get('status', None)) if r.get('SMTP', None) else None,
                'error': ''}

    @staticmethod
    def email_check_result(result):
        if not result:
            return 0
        return int(result['validity'] * 10000 + result['deliverability'] * 100
                   if result['validity'] > 0.1 and result['deliverability'] > 0.1 else 0)
