from chalice import Chalice
import boto3
from boto3.dynamodb.conditions import Key
import os

import json
import matplotlib.pyplot as plt
from matplotlib import ticker
import logging
from decimal import Decimal
import pandas as pd

app = Chalice(app_name='steam-api')
app.debug = True

s3 = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')


dynamodb = boto3.resource('dynamodb')
# table = dynamodb.Table(os.environ.get('STEAM_TABLE', 'YourTableName'))
table= dynamodb.Table(os.environ['STEAM_TABLE'])
bucket = os.environ['BUCKET_NAME']

# logging 
logger = logging.getLogger()
logger.setLevel(logging.INFO)

@app.route('/')
def index():
    return {
        'about': 'Tracks Steam Top Sellers Over Time. Free games do not count',
        'resources': ['current', 'plot', 'trend'] 
        }


@app.route('/current')
def current():
    # return most recent top 10 game titles
    # scan table
    response = table.scan()

    # get last item
    items = response.get('Items', [])
    if not items:
        return {"response": "No data in table"}
    last_item = items[-1]
    #############

    # last_item = response['Items'][-1]
    if not last_item:
        logger.warning("No items found in database")
        return {"error": "no data available"}

    # pretty output
    header ="Current Top 10 Sellers\n"
    header += "-----------------------------------\n" 

    # process last item
    data = []
    for pos, title in enumerate(last_item['results_preview'], start=1):
        data.append(f"**{pos}.** {title}")
    pretty_resp = header + "\n".join(data)

    logger.info(f"Top 10 games processed" )


    # return as dict of top 10 games and ranks
    return {"response": pretty_resp }

# plot
@app.route('/plot')
def plot():
    # recent entries 
    response = table.query(
        KeyConditionExpression=Key('data_type').eq('steam_topsellers'),
        ScanIndexForward=False,
        Limit=30 
    )

    items = response["Items"]
    items.reverse()
    data = []
    for item in items:
        time = item['ingested_at']
        for pos, title in enumerate(item['results_preview'], start=1):
            data.append({'time': time, 'game': title, 'rank': pos})
    df = pd.DataFrame(data)

    # clean up time
    df['time'] = pd.to_datetime(df['time'], utc=True)
    df['time_est'] = df['time_est'] = df['time'].dt.tz_convert('US/Eastern')
    df['time_display'] = df['time_est'].dt.strftime('%b %d %I:%M %p')


    # plot 
    fig, ax = plt.subplots(figsize=(10, 6))
    pivot_df = df.pivot(index='time_display', columns='game', values='rank')

    top_curr_game = pivot_df.iloc[-1].nsmallest(15).index

    cmap = plt.get_cmap('tab20')
    for i, game in enumerate(top_curr_game):
        ax.plot(pivot_df.index, pivot_df[game], marker='o', label=game, linewidth = 2, color = cmap(i))

    # plot style
    ax.set_ylim(10.5, 0.5)
    ax.set_yticks(range(1,11))
    plt.xticks(rotation=45)
    plt.xlabel('Time(EST)')
    plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.title('Top 10 Steam Games Over Last 30 Hours')
    ax.xaxis.set_major_locator(ticker.MultipleLocator(3))

    # save and upload to s3
    plt.tight_layout()
    plt.savefig('/tmp/bump_plot.png', bbox_inches='tight')

    # upload to s3
    try:
        logger.info(f"Uploading data to S3 bucket: {bucket} with filename bump_plot.png")
        s3.upload_file('/tmp/bump_plot.png', bucket, 'plot/bump_plot.png')
        
        logger.info("Upload complete")
    except Exception as e:
        logger.exception("Upload failed")
        raise e

    # return link to upload 
    return {"response": f"https://{bucket}.s3.us-east-1.amazonaws.com/plot/bump_plot.png"}


# trend
@app.route('/trend')
def trend():
    response = table.query(
        KeyConditionExpression=Key('data_type').eq('steam_topsellers'),
        ScanIndexForward=True
    )
    items = response["Items"]
    data = []
    for item in items:
        time = item['ingested_at']
        for pos, title in enumerate(item['results_preview'], start=1):
            data.append({'time': time, 'game': title, 'rank': pos})
    df = pd.DataFrame(data)

    # clean up time
    df['time'] = pd.to_datetime(df['time'],utc=True)
    df['time_est'] = df['time_est'] = df['time'].dt.tz_convert('US/Eastern')
    df['time_display'] = df['time_est'].dt.strftime('%b %d %I:%M %p')

    freq = df['game'].value_counts()

    cons_top3 = freq.head(3).to_dict()
    
    result  = {
        "most_consistent_game": freq.idxmax(),
        "appearances": int(freq.max()),
        "summary": cons_top3
    }
    header = "Most Consistent Top Sellers\n"
    header += "-----------------------------------\n"
    header += f"{freq.idxmax()}\n"
    header += "Appearances: " + str(int(freq.max())) + "\n\n"
    header += "Top 3 Most Frequent:\n"
    header += "------------------------\n"

    for game, count in cons_top3.items():
        header += f"{game}: {count/24} days \n"
    return{
        "response" : header
    }

