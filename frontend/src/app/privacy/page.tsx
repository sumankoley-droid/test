import type { Metadata } from "next";

import { LegalPage } from "@/components/legal/legal-page";

export const metadata: Metadata = { title: "Privacy policy" };

export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy policy" updated="[date]">
      <p>
        TutorNest is operated by [company name, address]. This policy explains what we collect when you use
        TutorNest, why, and who can see it.
      </p>

      <h2>What we collect</h2>
      <ul>
        <li>Account details: name, email address, mobile number and a password (stored only as a one-way hash).</li>
        <li>For teachers: qualification, experience, subjects, fees, city and area, a short bio, a signature image for certificates, and the certificates and ID proof you upload for verification.</li>
        <li>For teachers who receive payouts: bank account or UPI details, stored encrypted.</li>
        <li>For students: optional parent email and mobile number, bookings, test answers and results, class attendance and join times, leave requests and certificates.</li>
        <li>Payments: amounts, dates and the payment gateway&apos;s transaction reference. Card and UPI details go directly to the payment gateway; we never receive or store them.</li>
      </ul>

      <h2>Who can see it</h2>
      <ul>
        <li>Students see a teacher&apos;s public profile, never their email or phone, until the teacher accepts a booking. After acceptance, both sides see each other&apos;s contact details.</li>
        <li>Teacher documents (certificates, ID proof) are visible only to our verification team.</li>
        <li>Teachers see the tests, results and attendance of their own students. Parents receive results and attendance alerts if a parent contact was given.</li>
        <li>Service providers process data for us: the payment gateway [name], email and SMS providers [names], and Google or Zoom when a teacher connects their account for class links.</li>
      </ul>

      <h2>How we protect it</h2>
      <p>
        The service runs over HTTPS. Passwords are hashed, bank details and connected-account tokens are encrypted,
        and uploaded documents are stored privately and never published.
      </p>

      <h2>How long we keep it</h2>
      <p>[State how long accounts, documents, results, attendance and payment records are kept, including any period required for tax records.]</p>

      <h2>Your choices</h2>
      <p>
        You can update your profile at any time. To get a copy of your data, correct it or close your account, contact
        [support email].
      </p>

      <h2>Contact</h2>
      <p>[Grievance officer or support contact: name, email, address.]</p>
    </LegalPage>
  );
}
