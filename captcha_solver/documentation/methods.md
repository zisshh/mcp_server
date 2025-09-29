#1 createTask : creating a task
Description
This method creates a task for solving selected captcha type. In the parameters you need to pass the client authorization data, typed task data and other optional parameters.

Method address
https://api.capmonster.cloud/createTask

Request format: JSON POST

Request parameters
clientKey
Type: String
Required: Yes
Your unique account key, API key (You can find it here)

task
Type: Task object
Required: Yes
Task data array. See list of available object descriptions here.

callbackUrl
Type: String
Required: No
Web address for sending the captcha task result. Data is sent by POST request.
The content is identical to the response of the getTaskResult method.
The content of the response is not checked and you should accept the request in 2 seconds then the connection will be closed.

Example of using the callbackUrl function:

{
  "clientKey": "API_KEY",
  "task": {
    "type": "NoCaptchaTaskProxyless",
    "websiteURL": "https://lessons.zennolab.com/captchas/recaptcha/v2_simple.php?level=high",
    "websiteKey": "6Lcg7CMUAAAAANphynKgn9YAgA4tQ2KI_iqRyTwd"
  },
  "callbackUrl": "https://yourwebsite.com/callback"
}


Request examples
Solving normal captcha with an image
Solving ReCaptcha2
Response structure
errorId
Type: Integer
Required: Yes
Error identificator.
0 - no errors, the task has been successfully created, task ID located in taskId property
1 - error, information about it is in the errorCode property

errorCode
Type: String
Required: No
Error code. Check out error list.

taskId
Type: Integer
Required: Yes
Task ID for further use in getTaskResult method.



-----------------------------------------------------------
#2 getTaskResult : request task result
Description
After you have created a task, you need to get its response by periodically checking the solving status.

Method address
https://api.capmonster.cloud/getTaskResult

request format: JSON POST

caution
Limit: 120 requests per task. If the limit is exceeded, the user's account may be temporarily locked.

Request parameters
clientKey
Type: String
Required: Yes
Unique key of your account.

taskId
Type: Integer
Required: Yes
ID which was obtained in createTask method.

Request example
{
  "clientKey":"API_KEY",
  "taskId": 7654321
}

Response structure
errorId
Type: Integer
Error identificator.
0 - no errors, no errorCode property;
1 - error, information about it is in the errorCode property.

errorCode
Type: String
Error code. Check out error list.

status
Type: String
processing - task is not ready yet;
ready - task complete, solution object can be found in solution property.

solution
Type: Object
Task result data. Different for each type of task.

Response example
Response is in process

{
  "errorCode": null,
  "errorDescription": null,
  "errorId": 0,
  "status": "processing"
}

Successful response

{
  "errorId":0,
  "status":"ready",
  "solution": {
    "text":"answer"
  }
}


------------------------------------------------------------
#3 getBalance : retrieve account balance
Method address
https://api.capmonster.cloud/getBalance

request format: JSON POST

Request parameters
clientKey
Type: String
Required: Yes
Unique key of your account

Body Example
{
  "clientKey": "API_KEY"
}

Response structure
errorId
Type: Integer
Error identificator.
0 - no error, no errorCode property
1 - error, information about it is in the errorCode property

errorCode
Type: String
Error code. Check out error list.

balance
Type: Decimal
Amount of money available

Example
{
 "errorId":0,
 "balance": 345.678
}



--------------------------------------------------------------
#4 getUserAgent
Description
It is important that when sending a captcha recognition request, you specify the current userAgent (UA) from the Windows operating system.

Using the current Windows user Agent helps to improve the accuracy of captcha recognition and reduce the number of errors.

METHOD ADDRESS
https://capmonster.cloud/api/useragent/actual