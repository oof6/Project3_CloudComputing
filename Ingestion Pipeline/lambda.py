import json
import requests
import datetime
import os
import boto3
import logging
from decimal import Decimal

s3 = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

#logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)


# search results from steam
def get_search_results(params):
    logger.info(f"Fetching data from Steam with params: {params}")

    # try to get search results 
    try: 
        req_sr = requests.get("https://store.steampowered.com/search/results/", params=params)
        req_sr.raise_for_status()
        #return req_sr.json()
        return json.loads(req_sr.text, parse_float=Decimal)
    except Exception as e: # if search fails
        logger.exception(f"Failed to fetch data from Steam: {e}")
        return None



def lambda_handler(event, context):
    logger.info("Lambda invoked and function started")

    # fetch data 
    params = {
    "filter": "topsellers",
    "hidef2p": 1,
    "page": 1,
    "json": 1
    }

    response = get_search_results(params)
    response_copy = response.copy()

    # if response empty
    if not response:
        logger.error("Failed to fetch data from Steam --> empty response")
        return {
            'statusCode' : 500,
            'body':'Failed to fetch data'
        }
    
    # timestamp 
    now = datetime.datetime.now(datetime.UTC)
    timestamp_str = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    

    # partition key 
    response['data_type'] = "steam_topsellers"
    # add timestamp to response
    response['ingested_at'] = timestamp_str

    # upload to s3 bucket
    bucket = os.environ['BUCKET_NAME']
    key = f"raw/{timestamp_str}_steam.json"

    try: 
        logger.info(f"Uploading data to S3 bucket: {bucket} with key: {key}")
        s3.put_object(
            Bucket = bucket, 
            Key = key, 
            Body= json.dumps(response, default=str) 
            ) 
    except Exception:
        logger.exception(f"Failed to upload data to S3 bucket: {bucket} with key: {key}")
    
    
    # for dynamodb
    results_list = response_copy.get('items', [])
    
    # only the titles of the top 10
    titles_only = [item.get('name', 'Unknown') for item in results_list[:10]]

    # first game
    first_game_title = titles_only[0] if titles_only else "Unknown"
    
    logger.info(f"First game title: {first_game_title}")


    
    items_to_save = {
        "data_type": "steam_topsellers", # partition key
        "ingested_at": timestamp_str, # sort key
        'total_count':len(results_list),
        'top_game': first_game_title,
        'results_preview': titles_only
    }

    # add to dynamodb table
    try: 
        logger.info(f"Saving data to DynamoDB table: {os.environ['STEAM_TABLE']}")
        table = dynamodb.Table(os.environ['STEAM_TABLE'])
        table.put_item(Item = items_to_save)
    except Exception as e: # if search fails
        logger.exception(f"Failed to save data to DynamoDB table: {os.environ['STEAM_TABLE']}")
        return {'statusCode': 500, 'body': f"DynamoDB failed: {str(e)}"}
    # table = dynamodb.Table(os.environ['STEAM_TABLE'])
    # table.put_item(Item = response)

    return {
        'statusCode': 200,
        'body': json.dumps(f"Successfully saved to {key}")
    }
