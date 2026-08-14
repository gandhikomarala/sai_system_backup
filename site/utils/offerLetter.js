const fs = require('fs');
const path = require('path');
const PDFDocument = require('pdfkit');

function generateOfferLetter({ employeeName, position, salary, joinDate }) {
  return new Promise((resolve, reject) => {
    try {
      const doc = new PDFDocument({ margin: 50, size: 'A4' });
      const buffers = [];
      doc.on('data', buffers.push.bind(buffers));
      doc.on('end', () => resolve(Buffer.concat(buffers)));
      doc.on('error', reject);

      const name = employeeName || 'Candidate';
      const pos = position || 'Developer';
      const sal = salary || 0;
      const formattedJoinDate = joinDate ? new Date(joinDate).toLocaleDateString('en-GB').replace(/\//g, '-') : '29-06-2026';
      const currentDate = new Date().toLocaleDateString('en-GB').replace(/\//g, '-');
      const year = new Date().getFullYear();

      function drawWatermark() {
        const bgPath = path.join(__dirname, '..', 'elevateiq-logo.png');
        if (fs.existsSync(bgPath)) {
          doc.save();
          doc.opacity(0.1);
          doc.image(bgPath, 75, 300, { width: 450 });
          doc.restore();
        }
      }

      // First page watermark
      drawWatermark();

      // Logo
      const logoPath = path.join(__dirname, '..', 'elevateiq-logo.png');
      if (fs.existsSync(logoPath)) {
        doc.image(logoPath, 50, 45, { width: 150 });
      }

      // Header details
      doc.font('Helvetica-Bold').fontSize(14).fillColor('#e94e1b')
         .text('APPOINTMENT LETTER', 50, 50, { align: 'right', width: 495 });
      
      doc.font('Helvetica').fontSize(10).fillColor('#333')
         .text(`Date: ${currentDate}`, 50, 70, { align: 'right', width: 495 })
         .text(`Ref: EIQ/HR/${year}/018`, 50, 85, { align: 'right', width: 495 });

      // Move cursor down past the header/logo for main content
      doc.y = 120;
      doc.x = 50;

      // Greeting
      doc.font('Helvetica-Bold').fontSize(11)
         .text(`Dear ${name},`, 50, doc.y, { width: 495 });
      
      doc.moveDown(0.5);

      // Intro
      doc.font('Helvetica').fontSize(10)
         .text(`We are delighted to welcome you to Elevate IQ Soft Tech Private Limited. We are pleased to offer you the position of `, { continued: true })
         .font('Helvetica-Bold').text(pos, { continued: true })
         .font('Helvetica').text(` at our `, { continued: true })
         .font('Helvetica-Bold').text(`Narasaraopet, AP`, { continued: true })
         .font('Helvetica').text(` office, effective `, { continued: true })
         .font('Helvetica-Bold').text(formattedJoinDate, { continued: true })
         .font('Helvetica').text(`. Your skills and enthusiasm make you a valued addition to our growing team.`);

      doc.moveDown(1.5);

      // Table 1 - Details
      const tableTop = doc.y;
      doc.font('Helvetica-Bold').fontSize(10)
         .rect(50, tableTop, 495, 20).fill('#f2f2f2').stroke();
      
      doc.fillColor('#333')
         .text('Position', 55, tableTop + 5)
         .text('Department', 180, tableTop + 5)
         .text('Date of Joining', 300, tableTop + 5)
         .text('Location', 420, tableTop + 5);

      doc.font('Helvetica').fontSize(10)
         .rect(50, tableTop + 20, 495, 20).stroke()
         .text(pos, 55, tableTop + 25)
         .text('IT', 180, tableTop + 25)
         .text(formattedJoinDate, 300, tableTop + 25)
         .text('Narasaraopet, AP', 420, tableTop + 25);

      doc.moveDown(3);
      doc.x = 50;

      // Section 1
      doc.font('Helvetica-Bold').fontSize(10).text('1. THIS APPOINTMENT IS SUBJECT TO');
      doc.font('Helvetica').fontSize(10).moveDown(0.5);
      doc.list([
        'You regularly attending the learning programs nominated by the Company and completing assessments in a timely manner as per the threshold criteria specified by the Company.',
        'The Company receiving appropriate and satisfactory replies from your referees. The decision of the Company in this regard will be final.',
        'Your producing acceptable certified documentary evidence of your date of birth — Birth Certificate, School Leaving Certificate, Passport copy, or an Affidavit attesting your date of birth. This date once accepted will be used for all employment purposes with no alterations permitted.',
        'Your producing certified evidence of your academic and professional qualifications.',
        'The Company receiving a satisfactory background check report covering past employment and education details.'
      ], { listType: 'letter' });

      doc.moveDown();

      // Section 2
      doc.font('Helvetica-Bold').text('2. QUALITY PROGRAM TEST');
      doc.font('Helvetica').moveDown(0.5)
         .text('The Company places immense importance in ensuring employees have awareness of its quality processes and systems. Immediately upon commencement, you will undertake self-training and are expected to pass the Quality Test (QT) conducted by the Company. Training material is available on Company intranet. You will be governed by the applicable Quality Policy of the Company.');

      doc.moveDown();

      // Section 3
      doc.font('Helvetica-Bold').text('3. SEPARATION FROM SERVICE');
      doc.font('Helvetica').moveDown(0.5)
         .text("In the event you decide to leave, you shall give ninety (90) days' written notice to the Company. The Company may accept your resignation before expiry of the notice period or terminate your service by giving 90 days' notice or salary in lieu thereof.")
         .moveDown(0.5)
         .text("If you commit a breach of this agreement, are found guilty of misconduct (including absence without leave, violation of Company rules, regulations, or Code of Professional Conduct), or conduct yourself in a manner calculated to bring the Company into disrepute, the Company reserves the right to discharge you without notice or salary in lieu. Unauthorized leave exceeding five (5) working days shall be deemed voluntary resignation.");

      doc.moveDown();

      // Section 4
      doc.font('Helvetica-Bold').text('4. REMUNERATION AND OTHER TERMS');
      doc.font('Helvetica-Bold').moveDown(0.5).text('A. Annual Increments: ', { continued: true })
         .font('Helvetica').text('Annual increments are at the sole discretion of Management. Employees joining April–December are eligible for appraisal in the subsequent financial year. Those joining January–March are not eligible for appraisal for that period. Pro-rated merit increases apply based on completed months.')
         .moveDown(0.5)
         .font('Helvetica-Bold').text('B. Leave / Leave Accumulation / Encashment: ', { continued: true })
         .font('Helvetica').text('Leave eligibility, accumulation, and encashment are governed by Company rules in force from time to time. Leave encashment is calculated on last drawn Basic Salary. The Company may at its discretion direct you to proceed on leave on such terms as it decides.');

      doc.moveDown();

      // Section 5
      doc.font('Helvetica-Bold').text('5. PROVIDENT FUND');
      doc.font('Helvetica').moveDown(0.5)
         .text("You are eligible to join the Company's Provident Fund from your date of joining. Please inform the Company whether you are presently or have previously been a member of any Provident Fund Scheme.");

      // New Page for next sections
      doc.addPage();
      drawWatermark();

      // Section 6
      doc.font('Helvetica-Bold').text('6. MATERNITY');
      doc.font('Helvetica').moveDown(0.5).text('Women employees shall be provided maternity-linked leave and benefits as per the Maternity Benefits Act.');
      doc.moveDown();

      // Section 7
      doc.font('Helvetica-Bold').text('7. RETIREMENT');
      doc.font('Helvetica').moveDown(0.5).text('You will retire from the services of the Company upon attaining the age of 58 years. Your date of birth as declared in your application shall be conclusive for all employment-related purposes and no alteration shall be permissible at any time.');
      doc.moveDown();

      // Section 8
      doc.font('Helvetica-Bold').text('8. TRANSFER');
      doc.font('Helvetica').moveDown(0.5).text("You may from time to time be transferred to any of the Company's Branches, Departments, or Divisions in India or abroad, or to its holding/subsidiary/associate/allied companies. The Company may also second or loan your services and may send you on deputation in India or abroad.");
      doc.moveDown();

      // Section 9
      doc.font('Helvetica-Bold').text('9. CONFIDENTIALITY');
      doc.font('Helvetica').moveDown(0.5).text("You shall not at any time, without the written consent of the Managing Director, disclose or divulge any proprietary information regarding the Company's affairs, administration, or research — whether confided to you or otherwise learned during service.");
      doc.moveDown();

      // Section 10
      doc.font('Helvetica-Bold').text('10. OTHERS');
      doc.font('Helvetica').moveDown(0.5).text('You must maintain all proprietary and confidential information of the Company and its clients in strict confidence, both during and after employment. Training, technologies, and know-how made available to you shall likewise remain confidential. Customer-specific NDAs shall be signed as required; violation of any such NDA may result in immediate discharge without notice.');
      doc.moveDown(0.5);
      doc.list([
        'You are required to provide a copy of your PAN (Permanent Account Number).',
        'The courts at Narasaraopet, Andhra Pradesh shall have exclusive jurisdiction over disputes arising from this agreement.',
        'If any provision is held invalid or unenforceable, the remaining provisions shall continue in full force and effect.',
        'Your service is governed by Company Policies including the Employee Handbook. The Company reserves the right to update policies, which will be communicated via intranet.',
        "Any inventions, processes, programs, IT solutions, or technologies created during your employment belong exclusively to the Company in perpetuity. You shall promptly disclose and assist in registering such IP in the Company's name.",
        'You must comply with all legal provisions and Company policies. Violations may result in immediate discharge without notice.',
        'You shall not bring any intellectual property of previous employers onto Company networks or devices.',
        'The Company is committed to a harassment-free workplace under the Prevention of Sexual Harassment Policy.',
        'You must devote full time and attention to the Company and may not take up any outside assignment — full-time, part-time, advisory, or honorary — without prior written consent.',
        'You may be required to travel abroad; a valid passport must be maintained at all times.',
        'Sponsored training or certifications require a service commitment period determined on a case-to-case basis. Costs are recoverable upon violation.',
        'Non-compete and non-solicitation obligations apply during service and for one (1) year post-separation, covering all clients, employees, and business relationships of the Company.'
      ], { listType: 'letter' });
      doc.moveDown();

      // Section 11
      doc.font('Helvetica-Bold').text('11. EMPLOYMENT BOND, SECURITY DEPOSIT & WELCOME KIT');
      doc.font('Helvetica-Bold').moveDown(0.5).text('A. One-Year Employment Commitment: ', { continued: true })
         .font('Helvetica').text('The Employee agrees to remain in the employment of the Company for a minimum period of twelve (12) months from the date of joining. In consideration of the training, onboarding, operational support, and resources provided, the Employee voluntarily agrees to complete this minimum service period.')
         .moveDown(0.5)
         .font('Helvetica-Bold').text('B. Refundable Security Deposit: ', { continued: true })
         .font('Helvetica').text('The Employee shall pay a Refundable Security Deposit of ₹10,000 (Rupees Ten Thousand Only) at the time of joining, held as a safeguard against:');
      doc.moveDown(0.5).list([
        'Loss or damage of Company assets.',
        'Non-return of Company property.',
        'Breach of confidentiality obligations.',
        'Violation of employment terms and conditions.'
      ], { listType: 'bullet' });
      doc.text('The deposit shall be fully refunded without interest upon completion of one (1) year of continuous employment and clearance of all exit formalities.');
      
      doc.moveDown(0.5)
         .font('Helvetica-Bold').text('C. Mandatory Welcome Kit: ', { continued: true })
         .font('Helvetica').text('The Company shall provide a Welcome Kit containing onboarding materials, employee resources, and branded merchandise. The cost of ₹499 (Rupees Four Hundred Ninety-Nine Only) is mandatory for all joining employees. This amount may be deducted from salary or collected during onboarding and is non-refundable once issued.')
         .moveDown(0.5)
         .font('Helvetica-Bold').text('D. Recovery Authorization: ', { continued: true })
         .font('Helvetica').text('The Employee authorizes the Company to recover any outstanding dues, damages, penalties, notice pay, Welcome Kit charges, or other contractual liabilities from salary, incentives, final settlement, security deposit, or any other amounts payable, subject to applicable laws.');

      // New Page for Annexure & Signatures
      doc.addPage();
      drawWatermark();

      // Additional Legal
      doc.font('Helvetica-Bold').text('ADDITIONAL LEGAL CLAUSES');
      doc.font('Helvetica-Bold').moveDown(0.5).text('Data Protection & Privacy: ', { continued: true })
         .font('Helvetica').text('The Employee shall comply with all applicable data protection, privacy, cybersecurity, and information security laws, regulations, and Company policies during and after employment.')
         .moveDown(0.5)
         .font('Helvetica-Bold').text('Conflict of Interest: ', { continued: true })
         .font('Helvetica').text('The Employee shall immediately disclose any actual or potential conflict of interest that may affect the performance of duties or the interests of the Company.')
         .moveDown(0.5)
         .font('Helvetica-Bold').text('Electronic Communication: ', { continued: true })
         .font('Helvetica').text("All official communications sent to the Employee's registered email address, mobile number, or communication platform shall be deemed valid and legally served.")
         .moveDown(0.5)
         .font('Helvetica-Bold').text('Severability: ', { continued: true })
         .font('Helvetica').text('If any provision of this Agreement is held invalid or unenforceable by a court of competent jurisdiction, the remaining provisions shall continue in full force and effect.')
         .moveDown(0.5)
         .font('Helvetica-Bold').text('Entire Agreement: ', { continued: true })
         .font('Helvetica').text('This Appointment Letter, together with Company policies and annexures, constitutes the entire agreement between the Employee and the Company and supersedes all prior discussions, representations, or understandings.');

      doc.moveDown();

      // Annexure Table
      doc.font('Helvetica-Bold').text('ANNEXURE — SALARY STRUCTURE');
      doc.moveDown(0.5);
      const annY = doc.y;
      doc.rect(50, annY, 495, 20).fill('#f2f2f2').stroke();
      doc.fillColor('#333')
         .text('Component', 55, annY + 5)
         .text('Per Month (Rs.)', 250, annY + 5)
         .text('Per Annum (Rs.)', 400, annY + 5);

      const aSal = Number(sal);
      const annual = aSal * 12;

      doc.font('Helvetica')
         .rect(50, annY + 20, 495, 20).stroke()
         .text('Consolidated Salary (Basic)', 55, annY + 25)
         .text(aSal.toLocaleString('en-IN'), 250, annY + 25)
         .text(annual.toLocaleString('en-IN'), 400, annY + 25);

      doc.rect(50, annY + 40, 495, 20).stroke()
         .text('House Rent Allowance', 55, annY + 45).text('—', 250, annY + 45).text('—', 400, annY + 45);

      doc.rect(50, annY + 60, 495, 20).stroke()
         .text('Supplementary Allowance', 55, annY + 65).text('—', 250, annY + 65).text('—', 400, annY + 65);

      doc.rect(50, annY + 80, 495, 20).stroke()
         .text('Provident Fund (Company)', 55, annY + 85).text('—', 250, annY + 85).text('—', 400, annY + 85);

      doc.font('Helvetica-Bold')
         .rect(50, annY + 100, 495, 20).stroke()
         .text('TOTAL CTC', 55, annY + 105)
         .text(aSal.toLocaleString('en-IN'), 250, annY + 105)
         .text(annual.toLocaleString('en-IN'), 400, annY + 105);

      doc.moveDown(8);
      doc.x = 50;

      // Signatures
      doc.font('Helvetica').text('Looking forward to a long and fruitful association. Congratulations and welcome to Elevate IQ!');
      doc.moveDown(3);

      doc.text('_____________________________', 50, doc.y);
      doc.moveDown(0.5);
      doc.font('Helvetica-Bold').text('Authorized Signatory');
      doc.font('Helvetica').text('Elevate IQ Soft Tech Private Limited');

      // Final signature page
      doc.addPage();
      drawWatermark();
      doc.font('Helvetica-Bold').text('AUTHORIZATION / DECLARATION / ACKNOWLEDGEMENT');
      doc.font('Helvetica-Bold').moveDown(0.5).text('Authorization: ', { continued: true })
         .font('Helvetica').text(`I, ${name}, authorize Elevate IQ Soft Tech Private Limited and its representatives to conduct a pre- or post-employment background check of my past employments, including UAN Records check, education, identity proof authentications, criminal checks, and credit checks, along with such other checks as may be mandated by organizational requirements. I understand my employment is subject to a positive background check.`)
         .moveDown(0.5)
         .font('Helvetica-Bold').text('Acknowledgement: ', { continued: true })
         .font('Helvetica').text('I accept the terms and conditions as set out in this Appointment Letter.')
         .moveDown(0.5)
         .font('Helvetica-Bold').text('Employee Consent Form: ', { continued: true })
         .font('Helvetica').text(`I, ${name}, confirm that I voluntarily share my Personal Information with Elevate IQ Soft Tech Private Limited for: (a) validating my CV and conducting background/medical checks; (b) any action required in the context of my employment. I agree and allow the Company to share my Personal Information with third parties or customers insofar as necessary in connection with my employment. I confirm the accuracy of all Personal Information provided.`)
         .moveDown(0.5)
         .text('By accepting this offer letter, the employee agrees to abide by the above-mentioned terms and conditions.');

      doc.moveDown(4);

      const sigY = doc.y;
      doc.font('Helvetica-Bold').text('Employee Name: ', 50, sigY).font('Helvetica').text(name, 150, sigY);
      doc.font('Helvetica-Bold').text('Employee Signature: ', 50, sigY + 20).font('Helvetica').text('_____________________', 170, sigY + 20);
      doc.font('Helvetica-Bold').text('Location: ', 50, sigY + 40).font('Helvetica').text('_____________________', 110, sigY + 40);
      doc.font('Helvetica-Bold').text('Date: ', 50, sigY + 60).font('Helvetica').text('_____________________', 90, sigY + 60);

      doc.font('Helvetica-Bold').fontSize(9).fillColor('#666')
         .text('Elevate IQ Soft Tech Private Limited', 50, 750, { align: 'center' })
         .font('Helvetica')
         .text('BANK STREET ARUNDALPET, ARUNDALPET (NSV) NARASARAOPET, Narasannapeta, Andhra Pradesh 522601', { align: 'center' });

      doc.end();
    } catch (err) {
      reject(err);
    }
  });
}

module.exports = { generateOfferLetter };
