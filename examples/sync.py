from pprint import pprint
from google_custom_search import CustomSearch, RequestsAdapter


customsearch = CustomSearch(RequestsAdapter())
for item in customsearch.search("pip install google-custom-search"):
    pprint(item.data)
