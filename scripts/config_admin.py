#!/usr/bin/env python3
"""Nacos Config v3: non-sensitive examples, no credential output."""
import argparse
from urllib.error import HTTPError
from urllib.parse import urlencode
from pathlib import Path
import nacos_admin as nacos
ROOT = Path(__file__).resolve().parents[1]
GROUP = "PERSONAL_GROUP"

def read(token, namespace, data_id):
    params = urlencode({'namespaceId':namespace,'groupName':GROUP,'dataId':data_id})
    return nacos.request('/nacos/v3/admin/cs/config?'+params,token=token)['data']['content']

def publish(token, namespace, data_id, content):
    result = nacos.request('/nacos/v3/admin/cs/config',
        {'namespaceId':namespace,'groupName':GROUP,'dataId':data_id,
         'content':content,'type':'properties'},token=token)
    if result.get('data') is not True: raise RuntimeError('Config publish failed')

def initialize():
    token = nacos.login()
    for env in ('dev','test','prod'):
        namespace = 'community-repair-'+env
        exists=nacos.request('/nacos/v3/admin/core/namespace/check?'+urlencode({'namespaceId':namespace}),token=token)['data']
        if not exists:
            nacos.request('/nacos/v3/admin/core/namespace',
                {'namespaceId':namespace,'namespaceName':'Community Repair '+env,
                 'namespaceDesc':'Non-sensitive '+env+' configuration'},token=token)
        for sample in sorted((ROOT/'config/nacos'/env).glob('*.properties')):
            try:
                read(token,namespace,sample.name)
                print('EXISTING_CONFIG_PRESERVED '+namespace+' / '+sample.name)
            except HTTPError as error:
                if error.code != 404: raise
                publish(token,namespace,sample.name,sample.read_text(encoding='utf-8'))
                print('CONFIG_CREATED '+namespace+' / '+sample.name)
    print('NACOS_CONFIG_INITIALIZATION=PASS; credentials omitted')

if __name__ == '__main__':
    try:
        parser=argparse.ArgumentParser();parser.add_argument('action',choices=['init']);parser.parse_args()
        initialize()
    except Exception as error:
        print('NACOS_CONFIG_INITIALIZATION=FAIL; '+type(error).__name__)
        raise SystemExit(1)
