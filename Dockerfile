FROM continuumio/miniconda3:24.9.2-0

RUN apt-get update && apt-get install ffmpeg libsm6 libxext6 -y

WORKDIR /scripts
ADD environment.yaml ./
RUN conda env update --name base --file environment.yaml

ADD src/app.py ./
ADD src/image_utils.py ./
ADD src/inventory.py ./
ADD src/rekognize.py ./

VOLUME /storage

# CMD ["python", "app.py"]
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:8050", "app:server"]