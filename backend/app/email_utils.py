import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
import json
from dotenv import load_dotenv

load_dotenv()

def send_email_notification(to_email: str, subject: str, data: dict):
    # Get credentials from env
    sender_email = os.getenv("EMAIL_USER")
    sender_password = os.getenv("EMAIL_PASSWORD")
    
    if not sender_email or not sender_password:
        print("Warning: EMAIL_USER or EMAIL_PASSWORD not set. Skipping email.")
        return

    try:
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = to_email
        msg['Subject'] = subject

        # HTML Body
        html_body = f"""
        <html>
          <head>
            <style>
              body {{ font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; background-color: #f6f6f6; margin: 0; padding: 0; }}
              .container {{ max-width: 600px; margin: 20px auto; background: #ffffff; border-radius: 8px; overflow: hidden; box-shadow: 0 0 10px rgba(0,0,0,0.1); }}
              .header {{ background-color: #4a90e2; color: #ffffff; padding: 20px; text-align: center; }}
              .header h2 {{ margin: 0; font-size: 24px; }}
              .content {{ padding: 30px; color: #333333; line-height: 1.6; }}
              .highlight-box {{ background-color: #f0f7ff; border-left: 4px solid #4a90e2; padding: 15px; margin: 20px 0; }}
              .data-table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
              .data-table th {{ text-align: left; color: #666; font-size: 12px; text-transform: uppercase; padding: 10px 0; border-bottom: 1px solid #eee; }}
              .data-table td {{ padding: 10px 0; border-bottom: 1px solid #eee; font-size: 16px; font-weight: 500; }}
              .footer {{ background-color: #f6f6f6; padding: 20px; text-align: center; font-size: 12px; color: #999; }}
              .strong {{ color: #4a90e2; font-weight: bold; }}
            </style>
          </head>
          <body>
            <div class="container">
              <div class="header">
                <h2>Room Seating Change</h2>
              </div>
              <div class="content">
                <p>Hello Admin,</p>
                <p>The following room allocation change has been successfully processed in the system.</p>
                
                <div class="highlight-box">
                  <span style="font-size: 14px; color: #666;">Moving from</span><br>
                  <strong style="font-size: 20px;">{data.get('prev_room', 'N/A')}</strong> 
                  <span style="margin: 0 10px;">&rarr;</span> 
                  <span style="font-size: 14px; color: #666;">To New Room</span><br>
                  <strong style="font-size: 20px; color: #4a90e2;">{data.get('new_room', 'N/A')}</strong>
                </div>

                <table class="data-table">
                  <tr>
                    <th>Exam Name</th>
                    <td>{", ".join(data.get('exam_name', []))}</td>
                  </tr>
                  <tr>
                    <th>Time Slot</th>
                    <td>{data.get('exam_slot', 'N/A')}</td>
                  </tr>
                  <tr>
                    <th>Students Affected</th>
                    <td>{data.get('affected_students', 0)}</td>
                  </tr>
                  <tr>
                    <th>USN Range</th>
                    <td style="font-family: monospace;">{data.get('usn_range', 'N/A')}</td>
                  </tr>
                </table>

              </div>
              <div class="footer">
                <p>This is an automated notification from the Exam Seating System.</p>
              </div>
            </div>
          </body>
        </html>
        """
        
        # Attach both plain and HTML versions
        plain_text = f"Room Change Summary:\nMoved From: {data.get('prev_room')} To: {data.get('new_room')}\nStudents: {data.get('affected_students')}\nUSN Range: {data.get('usn_range')}"
        
        msg.attach(MIMEText(plain_text, 'plain'))
        msg.attach(MIMEText(html_body, 'html'))

        # Connect to Gmail SMTP (standard)
        # using port 587 for TLS
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.send_message(msg)
        server.quit()
        print(f"Email sent successfully to {to_email}")
        
    except Exception as e:
        print(f"Failed to send email: {e}")
