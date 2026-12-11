"""AI Talk Arena を AWS (非公開S3 + CloudFront) へ公開・更新する。

使い方: python scripts/deploy_aws.py
必要なもの: boto3 と AWS 認証情報(既定プロファイル)。

何度実行してもよい。無いリソースだけを作り、index.html と lib/ をアップロードして、
CloudFront のキャッシュを消す。S3 は非公開のままで、閲覧は CloudFront の URL だけから行う。
"""
import json
import mimetypes
import sys
import time
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

NAME = "ai-talk-arena"
REGION = "ap-northeast-1"
COMMENT = "AI Talk Arena share"
CACHE_POLICY = "658327ea-f89d-4fab-a63d-7e88639e58f6"  # AWS管理ポリシー CachingOptimized
HEADERS_POLICY = "67f7725c-6f97-4210-82d7-5512b31e9d03"  # AWS管理ポリシー SecurityHeadersPolicy
ROOT = Path(__file__).resolve().parent.parent

sys.stdout.reconfigure(encoding="utf-8")
ident = boto3.client("sts").get_caller_identity()
account = ident["Account"]
owner = ident["Arn"].rsplit("/", 1)[-1]
bucket = f"{NAME}-share-{account}"
s3 = boto3.client("s3", region_name=REGION)
cf = boto3.client("cloudfront")


def ensure_bucket():
    try:
        s3.head_bucket(Bucket=bucket, ExpectedBucketOwner=account)
        return
    except ClientError as e:
        if e.response["Error"]["Code"] != "404":
            raise
    s3.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": REGION})
    s3.get_waiter("bucket_exists").wait(Bucket=bucket)
    s3.put_public_access_block(Bucket=bucket, PublicAccessBlockConfiguration={
        "BlockPublicAcls": True, "IgnorePublicAcls": True,
        "BlockPublicPolicy": True, "RestrictPublicBuckets": True})
    s3.put_bucket_tagging(Bucket=bucket, Tagging={"TagSet": [
        {"Key": "owner", "Value": owner}, {"Key": "project", "Value": NAME}]})
    print("作成: S3バケット", bucket)


def upload():
    files = [ROOT / "index.html"] + sorted(p for p in (ROOT / "lib").rglob("*") if p.is_file())
    for p in files:
        key = p.relative_to(ROOT).as_posix()
        ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".ttf": "font/ttf"}.get(p.suffix) or mimetypes.guess_type(p.name)[0] \
            or "application/octet-stream"
        cache = "no-cache" if p.suffix == ".html" else "public, max-age=86400"
        s3.put_object(Bucket=bucket, Key=key, Body=p.read_bytes(), ContentType=ctype,
                      CacheControl=cache, ExpectedBucketOwner=account)
    print("アップロード:", len(files), "ファイル")


def ensure_oac():
    name = f"{NAME}-oac"
    for o in cf.list_origin_access_controls()["OriginAccessControlList"].get("Items", []):
        if o["Name"] == name:
            return o["Id"]
    r = cf.create_origin_access_control(OriginAccessControlConfig={
        "Name": name, "SigningProtocol": "sigv4", "SigningBehavior": "always",
        "OriginAccessControlOriginType": "s3"})
    print("作成: OAC", name)
    return r["OriginAccessControl"]["Id"]


def ensure_distribution():
    domain = f"{bucket}.s3.{REGION}.amazonaws.com"
    for page in cf.get_paginator("list_distributions").paginate():
        for d in page["DistributionList"].get("Items", []):
            if any(o["DomainName"] == domain for o in d["Origins"]["Items"]):
                return d["Id"], d["ARN"], d["DomainName"], False
    origin = "s3-" + bucket
    r = cf.create_distribution_with_tags(DistributionConfigWithTags={
        "Tags": {"Items": [{"Key": "owner", "Value": owner}, {"Key": "project", "Value": NAME}]},
        "DistributionConfig": {
            "CallerReference": f"{NAME}-{int(time.time())}",
            "Comment": COMMENT, "Enabled": True, "DefaultRootObject": "index.html",
            "PriceClass": "PriceClass_200", "HttpVersion": "http2", "IsIPV6Enabled": True,
            "Origins": {"Quantity": 1, "Items": [{
                "Id": origin, "DomainName": domain, "OriginAccessControlId": ensure_oac(),
                "S3OriginConfig": {"OriginAccessIdentity": ""}}]},
            "DefaultCacheBehavior": {
                "TargetOriginId": origin, "ViewerProtocolPolicy": "redirect-to-https",
                "Compress": True, "CachePolicyId": CACHE_POLICY,
                "ResponseHeadersPolicyId": HEADERS_POLICY,
                "AllowedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"],
                                   "CachedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]}}}}})
    d = r["Distribution"]
    print("作成: CloudFront", d["Id"])
    return d["Id"], d["ARN"], d["DomainName"], True


ensure_bucket()
upload()
dist_id, dist_arn, domain, created = ensure_distribution()
s3.put_bucket_policy(Bucket=bucket, ExpectedBucketOwner=account, Policy=json.dumps({
    "Version": "2012-10-17", "Statement": [{
        "Sid": "AllowCloudFrontOAC", "Effect": "Allow",
        "Principal": {"Service": "cloudfront.amazonaws.com"},
        "Action": "s3:GetObject", "Resource": f"arn:aws:s3:::{bucket}/*",
        "Condition": {"StringEquals": {"AWS:SourceArn": dist_arn}}}]}))
if not created:
    cf.create_invalidation(DistributionId=dist_id, InvalidationBatch={
        "Paths": {"Quantity": 1, "Items": ["/*"]}, "CallerReference": str(time.time())})
    print("キャッシュ削除を依頼しました(反映まで数分)")
else:
    print("CloudFront の配信開始を待っています(数分かかります)")
    cf.get_waiter("distribution_deployed").wait(Id=dist_id)
print(f"公開URL: https://{domain}/")
