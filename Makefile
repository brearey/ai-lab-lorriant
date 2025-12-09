include .env
REGISTRY_URI := "lorriant.cr.cloud.ru"
REPO_NAME := "mcp-finance-repo"
IMAGE_NAME := "mcp-finance"

all: rebuild run

build:
	sudo docker buildx build --platform linux/amd64 -t $(IMAGE_NAME) --no-cache .

rebuild: clean build

run:
	sudo docker run --rm -p $(PORT):$(PORT) -e PORT=$(PORT) $(IMAGE_NAME)

# restart from cache
rerun:
	sudo docker buildx build --platform linux/amd64 -t $(IMAGE_NAME) . && sudo docker run --rm -p $(PORT):$(PORT) -e PORT=$(PORT) $(IMAGE_NAME)

login:
	sudo docker login $(REGISTRY_URI) -u $(CLOUDRU_KEY_ID) -p $(CLOUDRU_KEY_SECRET)

tag:
	sudo docker tag $(IMAGE_NAME):latest $(REGISTRY_URI)/$(REPO_NAME):$(VERSION)

push:
	sudo docker push $(REGISTRY_URI)/$(REPO_NAME):$(VERSION)

inspector:
	npx @modelcontextprotocol/inspector

clean:
	sudo docker rmi mcp-finance
	sudo docker builder prune -f

btc:
	curl "https://api.coingecko.com/api/v3/simple/price?vs_currencies=usd&ids=bitcoin&x_cg_demo_api_key=$(COINGECKO_API_KEY)"

debug:
	@echo $(VERSION)
	@echo $(REGISTRY_URI)
	@echo $(PORT)
	@echo $(CLOUDRU_KEY_ID)
	@echo $(CLOUDRU_KEY_SECRET)