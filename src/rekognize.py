import os
import json
import base64
from openai import OpenAI 
import boto3
from botocore.exceptions import ClientError
from image_utils import heic_to_png


class RekognitionText:
    """Encapsulates an Amazon Rekognition text element."""

    def __init__(self, text_data):
        """
        Initializes the text object.

        :param text_data: Text data, in the format returned by Amazon Rekognition
                          functions.
        """
        self.text = text_data.get("DetectedText")
        self.kind = text_data.get("Type")
        self.id = text_data.get("Id")
        self.parent_id = text_data.get("ParentId")
        self.confidence = text_data.get("Confidence")
        self.geometry = text_data.get("Geometry")

    def to_dict(self):
        """
        Renders some of the text data to a dict.

        :return: A dict that contains the text data.
        """
        rendering = {}
        if self.text is not None:
            rendering["text"] = self.text
        if self.kind is not None:
            rendering["kind"] = self.kind
        if self.geometry is not None:
            rendering["polygon"] = self.geometry.get("Polygon")
        if self.confidence is not None:
            rendering["confidence"] = self.confidence
        return rendering


def detect_text_in_image(image_bytes, client=None):
    if not client:
        client = boto3.client('rekognition')
    
    resp = client.detect_text(Image={'Bytes': image_bytes})
    try:
        resp = client.detect_text(Image={'Bytes': image_bytes})
        texts = [RekognitionText(text) for text in resp["TextDetections"]]
        # print(f"Found {len(texts)} texts.")
    except ClientError:
        print("Couldn't detect text.")
        raise
    else:
        return texts
    
    
def filter_texts_by_confidence(texts, min_confidence=90):
    filtered_texts = [text for text in texts if text.confidence >= min_confidence]
    
    return filtered_texts


def split_lines_and_words(texts):
    lines = []
    for text in texts:
        if text.kind == "LINE":
            lines.append(text)
    
    words = []
    for text in texts:
        if text.kind == "WORD":
            words.append(text)
    
    return lines, words


def get_line_choices(lines):
    choices = []
    for line in lines:
        if len(line.text) >= 8:
            choices.append(line.text)
            
    return choices


def get_inv_num_choices(words):
    choices = []
    for word in words:
        if len(word.text) == 5 and word.text[0].isalpha() and word.text[3:].isnumeric():
            choices.append(word.text)
            
    return choices


def generate_choices_json(line_choices, inv_num_choices):
    choices_json = {
        "line_choices": line_choices,
        "inventory_number_choices": inv_num_choices
    }
    
    return json.dumps(choices_json, indent=4)


def openai_choice_selection(choices, client=None):
    if not client:
        client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        
    # Request to OpenAI API to extract inventory information
    response = client.chat.completions.create(
        # model="gpt-4o-2024-11-20",
        model="gpt-4o-mini-2024-07-18",
        messages=[
            {
                "role": "system",
                "content": [
                    {
                        "text": "Your job is to make decisions to assist with restaurant inventory. You must thing logically and examine the steps you will take step-by-step. Do not hallucinate. You will be provided a JSON as input. The JSON will have two keys. The first key will contains options for the description of a food item. You must examine each of the possible choices and select the one that best describes a food item. The second key will contains options for the inventory number. You must examine the choices to pick the value that is most likely the inventory number. The inventory number will either be one letter followed by four numbers or two letters followed by three numbers. Examples of the inventory number are: `H0143`, `K1874`, `GH421`,  and `BD635`.",
                        "type": "text"
                    }
                ]
            },
            {
                "role": "user", 
                "content": [
                    {
                        "text": choices,
                        "type": "text"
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


def aws_rekognition_extract_inventory_info(image_bytes, aws_client=None, oai_client=None):
    image_bytes = base64.b64decode(image_bytes)
    texts = detect_text_in_image(image_bytes, aws_client)
    # print(f"Found {len(texts)} texts.")
    texts = filter_texts_by_confidence(texts)
    # print(f"Filtered {len(texts)} texts.")
    lines, words = split_lines_and_words(texts)
    # print(f"Found {len(lines)} lines and {len(words)} words.")
    line_choices = get_line_choices(lines)
    # print(f"Line choices: {line_choices}")
    inv_num_choices = get_inv_num_choices(words)
    # print(f"Inventory Number choices: {inv_num_choices}")
    choices_json = generate_choices_json(line_choices, inv_num_choices)
    inventory_info = openai_choice_selection(choices_json, oai_client)
    
    return inventory_info
        


if __name__ == "__main__":
    # Example usage
    client = boto3.client('rekognition')
    oai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    print("Detecting text in image...")
    image_bytes = open("test.png", "rb").read()
    texts = detect_text_in_image(image_bytes, client)
    texts = filter_texts_by_confidence(texts)
    lines, words = split_lines_and_words(texts)
    line_choices = get_line_choices(lines)
    inv_num_choices = get_inv_num_choices(words)
    
    print("Possible descriptions:")
    for text in line_choices:
        print(text)
        
    print("\nPossible inventory numbers:")
    for text in inv_num_choices:
        print(text)

    choices_json = generate_choices_json(line_choices, inv_num_choices)
    print(choices_json)
    
    inventory_info = openai_choice_selection(choices_json, client=oai_client)
    print(json.dumps(inventory_info, indent=4))
    