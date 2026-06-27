#!/bin/bash

docker stop invapp
docker rm invapp

docker run --rm --name invapp -d --env-file .env -p 8050:8050 -v ${PWD}/storage:/storage invapp:latest
