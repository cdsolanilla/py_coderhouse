################################
PYTHON_VERSION=3.12
EXTERNAL_PORT=8090
DIR_NAME=${PWD##*/}
CONTAINER_NAME=$DIR_NAME
APP_SRC=$(pwd)/app
APP_DIR="/app"

CUSTOM_PARAMS="-p $EXTERNAL_PORT:5000"
#######################################

docker rm -f $CONTAINER_NAME

#######################################
docker run -d -it \
--name $CONTAINER_NAME \
$CUSTOM_PARAMS \
-v $APP_SRC:$APP_DIR \
-v $(pwd)/run-in-docker.sh:/run-in-docker.sh \
-v $(pwd)/requirements.txt:/requirements.txt \
-v $(pwd)/uwsgi.ini:/uwsgi.ini \
python:$PYTHON_VERSION sh /run-in-docker.sh

docker logs -f $CONTAINER_NAME
