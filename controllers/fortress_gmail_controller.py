import os.path
import base64
from email.mime.text import MIMEText
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import base64
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail, Attachment, FileContent, FileName, FileType, Disposition
from env import SENDGRID_API_KEY

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/gmail.send"]

def get_gmail_service():
    """Returns an authorized Gmail API service instance."""
    creds = None
    # Check if token.json file exists
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "client_secret_fortress.json", SCOPES
            )
            creds = flow.run_local_server(port=0)
        
        # Save the credentials for the next run
        with open("token.json", "w") as token:
            token.write(creds.to_json())
    
    return build("gmail", "v1", credentials=creds)


def create_message(sender, to, subject, name, file_path=None):
    html_content = f'''
    <html >
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400..900;1,400..900&display=swap" rel="stylesheet">
    <title>Document</title>
</head>


   
 
<body style="background-color: #f8f8f8;  margin: 0; padding: 0;">
    <div style="max-width: 800px; margin: auto; background-color: white; box-shadow: 0 0 10px rgba(0,0,0,0.1); border-radius: 8px; overflow: hidden; padding:1rem">
        <header style="background-color: #0c2a49; color: white; padding: 10px; text-align: center;">
            <p style="font-size: 60px; font-family: 'Playfair Display'; margin:0; ">FORTZA</p>
           
                <span style="font-size: 22px; font-family: 'Helvetica Neue'; font-style: italic; ">
                    Customized Transaction Security and <br/> Advanced Fraud Detection Solutions
                </span>
       
        </header>
       
       
        <main style="padding: 20px; font-family: 'Helvetica Neue', serif;">
            <p style="font-size: 15.5px; font-family: 'Helvetica Neue', serif;">Dear {name},</p>
            <p style="font-size: 15.5px; font-family: 'Helvetica Neue', serif;">Thank you for using Fortza by TDigital for your fraud transaction analysis needs. Your detailed fraud analysis report is now available for download.</p>
            <section style="margin-bottom: 20px; text-align: left;">
                <h2 style="background-color: #e6effb; padding: 10px; border-radius: 5px; color: black; font-size: 25px; text-align:center;">About Fortza</h2>
                <p style="line-height: 1.5;font-family: 'Helvetica Neue', serif; font-size: 15.5px;">Fortza is a sleek, straightforward, cloud-based software designed for fraud analysis. It enables users to upload their transaction data in JSON format, facilitating a comprehensive evaluation of fraud risks. Utilizing multiple AI models of your choosing, Fortza not only predicts the likelihood of fraud but also allows you to understand the influence of each model on the final outcome, enhancing decision-making accuracy.</p>
            </section>
            <div style="display: flex; justify-content: space-between; margin: 20px auto; gap:1.5rem;">
                <section style="width: 45%; margin-right: 10px;">
                    <h2 style="background-color: #e6effb; font-family: 'Helvetica Neue', serif; padding: 10px; border-radius: 5px; color: black; font-size: 25px; text-align:center;">Intended Use</h2>
                    <p style="font-size: 15.5px;font-family: 'Helvetica Neue', serif; padding-bottom: 10px; margin-bottom: 5px; padding-left: 20px;  padding-right: 20px;">Fortza is intended for use by businesses, organizations, and individuals who need to analyze transaction data and assess the likelihood of fraud associated with those transactions.</p>
                    <p style="font-size: 15.5px;font-family: 'Helvetica Neue', serif; padding-left: 20px;  padding-right: 20px;">Services Provided </p>
                    <ul style="padding-left: 20px; font-family: 'Helvetica Neue', serif;line-height: 1.5; font-size: 15.5px; text-align: left;">
                        <li><strong>Upload and Analyze:</strong> Upload your transaction data, analyze it using advanced AI models, and assess the likelihood of fraud associated with each transaction.</li>
                        <li><strong>Model Transparency:</strong> Understand the influence of each model on the final fraud prediction outcome, enhancing your decision-making accuracy.</li>
                        <li><strong>Customizable Analysis:</strong> Assign different weights to various factors contributing to the fraud risk assessment based on your priorities and risk tolerance.</li>
                    </ul>
                </section>
                <section style="width: 45%; margin-left: 10px;">
                    <h2 style="background-color: #e6effb; font-family: 'Helvetica Neue', serif;padding: 10px; border-radius: 5px; color: black; font-size: 25px; text-align:center;">How to Use Fortza</h2>
                    <ol style="padding-left: 20px;font-family: 'Helvetica Neue', serif; line-height: 1.5; font-size: 15.5px; text-align: left;">
                        <li>Enter your transaction data in JSON format into the provided field.</li>
                        <li>Select the layers you want to include in the analysis from the available options.</li>
                        <li>Assign weights to each layer based on your preferences and risk assessment priorities.</li>
                        <li>Toggle the 'Fatal' switch for any layer that you consider critical or deal-breaking.</li>
                        <li>Click the 'Go' button to initiate the analysis process.</li>
                        <li>Fortza will analyze the transaction data using its ensemble of AI models, considering the selected layers and their assigned weights.</li>
                        <li>The platform will display the results, including the fraud confidence score, reason, and an overall assessment for each layer.</li>
                    </ol>
                </section>
            </div>
            <p style="font-size: 15.5px;font-family: 'Helvetica Neue', serif;">We hope you find Fortza valuable in your fraud analysis efforts. Should you have any questions or need further assistance, please do not hesitate to reach out to our support team.</p>
            <p style="font-weight: bold; font-size: 15.5px;font-family: 'Helvetica Neue', serif;">Best regards,<br>The Fortza Team</p>
        </main>
        <footer style="text-align: center; padding: 20px;">
            <img src="https://t.digital/wp-content/uploads/2023/09/T-Digital-Horizontal-Logo-2-600x120.png" alt="Thanawalla Digital" style="max-width: 20%; height: auto;">
        </footer>
    </div>
</body>
</html>

    '''

    message = MIMEMultipart()
    message['to'] = to
    message['from'] = sender
    message['subject'] = subject

    # Attach the HTML content
    part1 = MIMEText(html_content, 'html')
    message.attach(part1)

    # Attach the file if provided
    if file_path:
        with open(file_path, 'rb') as file:
            part2 = MIMEBase('application', 'octet-stream')
            part2.set_payload(file.read())
            encoders.encode_base64(part2)
            part2.add_header('Content-Disposition', f'attachment; filename={file_path.split("/")[-1]}')
            message.attach(part2)

    raw = base64.urlsafe_b64encode(message.as_bytes())
    raw = raw.decode()
    return {'raw': raw}

def send_message(service, user_id, message):
    """Send an email message."""
    message = (service.users().messages().send(userId=user_id, body=message)
               .execute())
    return message
        
def send_email(sender, recipient, subject, name, file_path=None):
    html_content = f'''
    <html >
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <link rel="preconnect" href="https://fonts.googleapis.com">
        <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
        <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400..900;1,400..900&display=swap" rel="stylesheet">
            <title>Document</title>
        </head>
        <body style="background-color: #f8f8f8;  margin: 0; padding: 0;">
            <div style="max-width: 800px; margin: auto; background-color: white; box-shadow: 0 0 10px rgba(0,0,0,0.1); border-radius: 8px; overflow: hidden; padding:1rem">
                <header style="background-color: #0c2a49; color: white; padding: 10px; text-align: center;">
                    <p style="font-size: 60px; font-family: 'Playfair Display'; margin:0; ">FORTZA</p>
                        <span style="font-size: 22px; font-family: 'Helvetica Neue'; font-style: italic; ">
                            Customized Transaction Security and <br/> Advanced Fraud Detection Solutions
                        </span>
                </header>
                <main style="padding: 20px; font-family: 'Helvetica Neue', serif;">
                    <p style="font-size: 15.5px; font-family: 'Helvetica Neue', serif;">Dear {name},</p>
                    <p style="font-size: 15.5px; font-family: 'Helvetica Neue', serif;">Thank you for using Fortza by TDigital for your fraud transaction analysis needs. Your detailed fraud analysis report is now available for download.</p>
                    <section style="margin-bottom: 20px; text-align: left;">
                        <h2 style="background-color: #e6effb; padding: 10px; border-radius: 5px; color: black; font-size: 25px; text-align:center;">About Fortza</h2>
                        <p style="line-height: 1.5;font-family: 'Helvetica Neue', serif; font-size: 15.5px;">Fortza is a sleek, straightforward, cloud-based software designed for fraud analysis. It enables users to upload their transaction data in JSON format, facilitating a comprehensive evaluation of fraud risks. Utilizing multiple AI models of your choosing, Fortza not only predicts the likelihood of fraud but also allows you to understand the influence of each model on the final outcome, enhancing decision-making accuracy.</p>
                    </section>
                    <div style="display: flex; justify-content: space-between; margin: 20px auto; gap:1.5rem;">
                        <section style="width: 45%; margin-right: 10px;">
                            <h2 style="background-color: #e6effb; font-family: 'Helvetica Neue', serif; padding: 10px; border-radius: 5px; color: black; font-size: 25px; text-align:center;">Intended Use</h2>
                            <p style="font-size: 15.5px;font-family: 'Helvetica Neue', serif; padding-bottom: 10px; margin-bottom: 5px; padding-left: 20px;  padding-right: 20px;">Fortza is intended for use by businesses, organizations, and individuals who need to analyze transaction data and assess the likelihood of fraud associated with those transactions.</p>
                            <p style="font-size: 15.5px;font-family: 'Helvetica Neue', serif; padding-left: 20px;  padding-right: 20px;">Services Provided </p>
                            <ul style="padding-left: 20px; font-family: 'Helvetica Neue', serif;line-height: 1.5; font-size: 15.5px; text-align: left;">
                                <li><strong>Upload and Analyze:</strong> Upload your transaction data, analyze it using advanced AI models, and assess the likelihood of fraud associated with each transaction.</li>
                                <li><strong>Model Transparency:</strong> Understand the influence of each model on the final fraud prediction outcome, enhancing your decision-making accuracy.</li>
                                <li><strong>Customizable Analysis:</strong> Assign different weights to various factors contributing to the fraud risk assessment based on your priorities and risk tolerance.</li>
                            </ul>
                        </section>
                        <section style="width: 45%; margin-left: 10px;">
                            <h2 style="background-color: #e6effb; font-family: 'Helvetica Neue', serif;padding: 10px; border-radius: 5px; color: black; font-size: 25px; text-align:center;">How to Use Fortza</h2>
                            <ol style="padding-left: 20px;font-family: 'Helvetica Neue', serif; line-height: 1.5; font-size: 15.5px; text-align: left;">
                                <li>Enter your transaction data in JSON format into the provided field.</li>
                                <li>Select the layers you want to include in the analysis from the available options.</li>
                                <li>Assign weights to each layer based on your preferences and risk assessment priorities.</li>
                                <li>Toggle the 'Fatal' switch for any layer that you consider critical or deal-breaking.</li>
                                <li>Click the 'Go' button to initiate the analysis process.</li>
                                <li>Fortza will analyze the transaction data using its ensemble of AI models, considering the selected layers and their assigned weights.</li>
                                <li>The platform will display the results, including the fraud confidence score, reason, and an overall assessment for each layer.</li>
                            </ol>
                        </section>
                    </div>
                    <p style="font-size: 15.5px;font-family: 'Helvetica Neue', serif;">We hope you find Fortza valuable in your fraud analysis efforts. Should you have any questions or need further assistance, please do not hesitate to reach out to our support team.</p>
                    <p style="font-weight: bold; font-size: 15.5px;font-family: 'Helvetica Neue', serif;">Best regards,<br>The Fortza Team</p>
                </main>
                <footer style="text-align: center; padding: 20px;">
                    <img src="https://t.digital/wp-content/uploads/2023/09/T-Digital-Horizontal-Logo-2-600x120.png" alt="Thanawalla Digital" style="max-width: 20%; height: auto;">
                </footer>
            </div>
        </body>
    </html>
    '''
    
    message = Mail(
        from_email='fortzadnr@t.digital',
        to_emails=recipient,
        subject=subject,
        html_content=html_content
    )
    if file_path:
        with open(file_path, 'rb') as file:
            file_data = file.read()
            encoded_file = base64.b64encode(file_data).decode()
            attachment = Attachment()
            attachment.file_content = FileContent(encoded_file)
            attachment.file_type = FileType("application/octet-stream")
            attachment.file_name = FileName(os.path.basename(file_path))
            attachment.disposition = Disposition("attachment")
            message.attachment = attachment
    
    sg = SendGridAPIClient(SENDGRID_API_KEY)
    sg.send(message)
