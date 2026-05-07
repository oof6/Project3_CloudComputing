# Project3_CloudComputing
Discord Chalice lambda deployment 

##### Data Source: 
I chose to track the top sellers in the steam game store. I chose this because I like video games and I think it's interesting and informative to see what people are currently buying most. 
 
##### How often it's sampled and what the storage schema looks like.

The data is sampled every hour and is stored in a DynamoDB. The partion key is: `data_type `and the sort key is: `ingested_at` for when the data came in. It also has attributes `results_preview` to see the games, `top_game` which has the current #1 game,  and `total_count` which is the total number of results recieved.   

##### A description of each API resource and what it returns.

The `/current` endpoint returns the most recent top 10 of sellers 
The `/trend` endpoint returns the game that appears the most in the top 10 and its frequency and the top 3 frequencies
The `/plot` endpoint returns a plot of the changing rankings of the games for the last 30 hours 
