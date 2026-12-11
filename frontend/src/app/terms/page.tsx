import type { Metadata } from "next";

import { LegalPage } from "@/components/legal/legal-page";

export const metadata: Metadata = { title: "Terms of use" };

export default function TermsPage() {
  return (
    <LegalPage title="Terms of use" updated="[date]">
      <p>
        These terms apply to everyone who uses TutorNest, operated by [company name]. By creating an account you agree
        to them.
      </p>

      <h2>Accounts</h2>
      <ul>
        <li>Give accurate details and keep your password private. One account per person.</li>
        <li>We may block a student or suspend a teacher who breaks these terms. A blocked or suspended account cannot log in.</li>
      </ul>

      <h2>Teachers</h2>
      <ul>
        <li>Your profile is checked by our team before students can see it. We may reject or suspend a profile, and we tell you the reason.</li>
        <li>You are responsible for your classes, tests and study material, and for having the right to share them.</li>
        <li>Online classes run on Google Meet or Zoom; only links from those services are accepted.</li>
      </ul>

      <h2>Bookings, fees and payments</h2>
      <ul>
        <li>A booking becomes active when the teacher accepts it. Fees are attached to the booking at that point.</li>
        <li>The platform keeps a commission of [rate] on each fee payment; the rest is paid out to the teacher.</li>
        <li>Refunds are decided by our team. [Describe your refund policy.]</li>
        <li>[If you enable it: students with fees overdue beyond the set period may be blocked from classes and tests until they pay.]</li>
      </ul>

      <h2>Tests and certificates</h2>
      <ul>
        <li>Do not cheat in online tests. Switching tabs repeatedly can submit a test automatically.</li>
        <li>Certificates can be verified publicly by their number. We may revoke a certificate issued by mistake.</li>
      </ul>

      <h2>Liability</h2>
      <p>[Limitation of liability and governing law, as advised for your business.]</p>

      <h2>Contact</h2>
      <p>[Support email and address.]</p>
    </LegalPage>
  );
}
