 1. Data Sourcing Model: I have a few sources: one is a list of relevant data types and verticlethe second is the list of current data. it is ok that at the first phase new data would be at the level of that list, with specifications. an additional process (later on) will also go fetch this from the internent in some sort of scraping.
2. it doesn't have to be similarity based, but it will be based on a closed list as mentioned in the previous section
3. I think the loop is better, for immediate results and improvement metrics
4. let's keep 10% exploration
5. The list will be ordered by business priorities, so let's add this
6. Experience replay: agreed. Regression detection with rollback: this doesn't make sense, if I added data and performance dropped, I need to update the model, not the data. Data mixing strategy: agreed