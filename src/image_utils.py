import os
import io
import cv2
import json
import base64
import numpy as np
from openai import OpenAI 
from PIL import Image
from pillow_heif import register_heif_opener
from dotenv import load_dotenv


load_dotenv()
register_heif_opener()


# def heic_to_png(heic_bytes):
#     image_path = base64.b64decode(heic_bytes)
#     image_file = io.BytesIO(image_path)
#     image = Image.open(image_file)
#     width = 2048
#     aspect_ratio = width / float(image.width)
#     height = int((float(image.height) * float(aspect_ratio)))
#     image = image.resize((width, height), Image.LANCZOS)
#     png_data = io.BytesIO()
#     image.save(png_data, format="PNG")
#     png_data.seek(0)
#     encoded_image = encode_image(png_data.getvalue())
    
#     return encoded_image


def heic_to_png(heic_bytes):
    image_path = base64.b64decode(heic_bytes)
    image_file = io.BytesIO(image_path)
    image = Image.open(image_file)
    
    # image = image.convert("RGB")
    # image = np.array(image)[:, :, ::-1].copy()
    # gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)  # Converts to grayscale
    # gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)  # Resize image
    # gray = cv2.medianBlur(gray, 3)  # Reduces noise
    # gray = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 2)  # Enhance text
    # image = Image.fromarray(gray) 
    
    width = 1024
    aspect_ratio = width / float(image.width)
    height = int((float(image.height) * float(aspect_ratio)))
    image = image.resize((width, height), Image.LANCZOS)
    
    png_data = io.BytesIO()
    image.save(png_data, format="PNG")
    image.save('test.png', format="PNG")
    png_data.seek(0)
    encoded_image = encode_image(png_data.getvalue())
    
    return encoded_image


def encode_image(image_bytes):
    """
    Encodes an image in bytes to a base64-encoded string.
    Parameters:
    image_bytes (bytes): The image data in bytes.

    Returns:
    str: The base64-encoded string representation of the image.
    """
    return base64.b64encode(image_bytes).decode("utf-8")



def extract_inventory_number_from_image(image_path, client=None):
    """
    Extracts inventory information from a HEIC image using OpenAI's GPT-4 vision model.

    This function performs the following steps:
    1. Converts a HEIC image to PNG format.
    2. Scales the image to 512 pixels wide while maintaining the aspect ratio.
    3. Sends the converted image to OpenAI's GPT-4 model for analysis.
    4. Extracts the item description and inventory number from the image.

    Parameters:
    image_path (str): The file path to the HEIC image to be analyzed.

    Returns:
    dict: A dictionary containing the extracted inventory information with two keys:
        - 'description': A string describing the item.
        - 'inventory_number': A string representing the inventory number of the item.

    Note:
    This function requires an OpenAI API key to be set as an environment variable
    or provided directly in the code.
    """
    # Use OpenAI GPT-4 to extract inventory information from the converted image
    if not client:
        client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    # Request to OpenAI API to extract inventory information
    response = client.chat.completions.create(
        model="gpt-4o-2024-11-20",
        # model="gpt-4o-mini-2024-07-18",
        messages=[
            {
                "role": "system",
                "content": [
                    {
                        "text": "Your jobs is to analyze images and extract information. You should think about the task you are given step-by-step to ensure that your response is accurate.\n\nUsing the provided image, extract the item description and inventory number. \n\nThe identifies at the top of the label, such as `DR1234`, should be ignored as these are not the inventory number.\n\nThe item description will be on the left-hand side of the label in plain language. \n\nThe inventory number will be directly below the description on the left-hand side of the label. \nThe inventory number will either be one letter followed by four numbers or two letters followed by three numbers.\nExamples of the inventory number are: `H0143`, `K1874`, `GH421`,  and `BD635`.",
                        "type": "text"
                    }
                ]
            },
            {
                "role": "user", "content": [
                    {"type": "image_url", "image_url": {
                        "url": f"data:image/png;base64,{image_path}",
                        "detail": "high"
                        },
                    }
                ]
            }
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "inventory_analysis",
                "schema": {
                    "type": "object",
                    "required": [
                        "description",
                        "inventory_number"
                    ],
                    "properties": {
                        "description": {
                            "type": "string"
                        },
                        "inventory_number": {
                            "type": "string"
                        }
                    },
                    "additionalProperties": False
                },
                "strict": True
            }
        },
        temperature=1.0,
        max_tokens=512,
        top_p=1,
        frequency_penalty=0,
        presence_penalty=0
    )
    
    print(f"Response: {response.choices[0].message}")
    
    inventory_info = json.loads(response.choices[0].message.content)
    
    return inventory_info
