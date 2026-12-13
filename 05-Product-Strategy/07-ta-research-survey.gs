/**
 * AmberX - TA research survey. Creates a Google Form in YOUR Google account.
 * Generated from 05-Product-Strategy/07-ta-research-survey.md (VI) / _EN.md. Do not edit the questions here
 * by hand without updating those docs.
 *
 * How to run:
 *   1. Open https://script.google.com -> New project, paste this whole file, Save.
 *   2. Choose the function createSurvey and press Run. Allow the permissions Google asks for
 *      (create forms and, for the response sheet, spreadsheets in your Drive).
 *   3. View -> Logs (or Executions) shows the form link to share and the edit link.
 * The form does not collect email addresses. Run it once; each run creates a new form.
 */
var SURVEY = {
 "title": "Khảo sát: Công việc của TA và tiêu chí khi tìm nguồn, sàng lọc, chấm điểm và phỏng vấn",
 "desc": "Khảo sát này tìm hiểu công việc hằng ngày của người làm tuyển dụng (TA) và các tiêu chí bạn dùng khi tìm nguồn, sàng lọc CV, chấm điểm và phỏng vấn. Kết quả dùng để thiết kế một công cụ hỗ trợ TA.\n\n• Ẩn danh: form không thu email hay tên của bạn.\n• Không ghi tên ứng viên, tên công ty hay thông tin cá nhân của bất kỳ ai trong câu trả lời.\n• Kết quả chỉ được dùng ở dạng tổng hợp.\n• Thời gian: khoảng 6–8 phút. Câu không có dấu * có thể bỏ qua.",
 "confirm": "Cảm ơn bạn đã dành thời gian. Câu trả lời đã được ghi nhận.",
 "consent": {
  "q": "Bạn đồng ý tham gia khảo sát ẩn danh này và cho phép dùng câu trả lời ở dạng tổng hợp?",
  "yes": "Đồng ý",
  "no": "Không đồng ý (kết thúc khảo sát)"
 },
 "sections": [
  {
   "t": "1. Về bạn",
   "h": "Thông tin chung, không định danh.",
   "q": [
    {
     "type": "mc",
     "t": "Vai trò hiện tại của bạn",
     "c": [
      "In-house TA / Recruiter",
      "TA Lead / TA Manager",
      "Agency / Headhunter",
      "HR Generalist / HRBP kiêm tuyển dụng",
      "Hiring manager"
     ],
     "req": true,
     "other": true
    },
    {
     "type": "mc",
     "t": "Số năm kinh nghiệm tuyển dụng",
     "c": [
      "Dưới 1 năm",
      "1–3 năm",
      "3–5 năm",
      "5–10 năm",
      "Trên 10 năm"
     ],
     "req": true,
     "other": false
    },
    {
     "type": "mc",
     "t": "Ngành",
     "c": [
      "IT / phần mềm",
      "Ngân hàng / tài chính / bảo hiểm",
      "Sản xuất",
      "Bán lẻ / FMCG",
      "Năng lượng / tiện ích",
      "Tư vấn / dịch vụ chuyên nghiệp",
      "Logistics"
     ],
     "req": true,
     "other": true
    },
    {
     "type": "mc",
     "t": "Bạn quản lý ứng viên bằng gì?",
     "c": [
      "Excel / Google Sheets",
      "Email và thư mục",
      "Phần mềm ATS",
      "Không biết"
     ],
     "req": true,
     "other": true
    }
   ]
  },
  {
   "t": "2. Thời gian và công việc",
   "h": "",
   "q": [
    {
     "type": "grid",
     "t": "Mỗi tuần bạn dành khoảng bao nhiêu thời gian cho từng việc?",
     "rows": [
      "Tìm nguồn ứng viên (sourcing)",
      "Đọc và sàng lọc CV",
      "Gọi điện sàng lọc",
      "Xếp lịch phỏng vấn",
      "Phỏng vấn",
      "Thu và tổng hợp feedback",
      "Offer, đàm phán",
      "Báo cáo, cập nhật số liệu",
      "Liên lạc ứng viên (email, tin nhắn)"
     ],
     "cols": [
      "Gần như không",
      "Dưới 2 giờ",
      "2–5 giờ",
      "5–10 giờ",
      "Trên 10 giờ"
     ],
     "req": true
    },
    {
     "type": "cb",
     "t": "3 việc bạn thấy tốn công hoặc phí thời gian nhất (tối đa 3)",
     "c": [
      "Tìm nguồn ứng viên (sourcing)",
      "Đọc và sàng lọc CV",
      "Gọi điện sàng lọc",
      "Xếp lịch phỏng vấn",
      "Phỏng vấn",
      "Thu và tổng hợp feedback",
      "Offer, đàm phán",
      "Báo cáo, cập nhật số liệu",
      "Liên lạc ứng viên (email, tin nhắn)"
     ],
     "req": true,
     "other": false,
     "max": 3
    },
    {
     "type": "grid",
     "t": "Bạn muốn máy hỗ trợ từng việc ở mức nào?",
     "rows": [
      "Tìm nguồn ứng viên (sourcing)",
      "Đọc và sàng lọc CV",
      "Gọi điện sàng lọc",
      "Xếp lịch phỏng vấn",
      "Phỏng vấn",
      "Thu và tổng hợp feedback",
      "Offer, đàm phán",
      "Báo cáo, cập nhật số liệu",
      "Liên lạc ứng viên (email, tin nhắn)"
     ],
     "cols": [
      "Giữ làm tay",
      "Máy soạn nháp, tôi sửa",
      "Máy làm, tôi duyệt",
      "Máy làm hết"
     ],
     "req": true
    }
   ]
  },
  {
   "t": "3. Tìm nguồn và nhận CV",
   "h": "",
   "q": [
    {
     "type": "cb",
     "t": "Bạn dùng những kênh nào để có CV?",
     "c": [
      "LinkedIn",
      "TopCV",
      "VietnamWorks",
      "ITviec",
      "CareerViet",
      "Nhóm Facebook / Zalo",
      "Giới thiệu nội bộ (referral)",
      "Headhunter / agency",
      "Trang tuyển dụng của công ty",
      "Kho ứng viên cũ",
      "Trường đại học, job fair"
     ],
     "req": true,
     "other": true,
     "max": null
    },
    {
     "type": "mc",
     "t": "Kênh nào cho ứng viên chất lượng nhất?",
     "c": [
      "LinkedIn",
      "TopCV",
      "VietnamWorks",
      "ITviec",
      "CareerViet",
      "Nhóm Facebook / Zalo",
      "Giới thiệu nội bộ (referral)",
      "Headhunter / agency",
      "Trang tuyển dụng của công ty",
      "Kho ứng viên cũ",
      "Trường đại học, job fair"
     ],
     "req": true,
     "other": true
    },
    {
     "type": "cb",
     "t": "CV đến tay bạn ở dạng nào?",
     "c": [
      "File PDF",
      "File Word",
      "Ảnh chụp / bản scan",
      "Hồ sơ trên job board hoặc LinkedIn (không có file)",
      "Nội dung trong email",
      "Danh sách Excel"
     ],
     "req": true,
     "other": false,
     "max": null
    }
   ]
  },
  {
   "t": "4. Sàng lọc CV",
   "h": "",
   "q": [
    {
     "type": "mc",
     "t": "Trung bình mỗi vị trí bạn nhận bao nhiêu CV?",
     "c": [
      "Dưới 20",
      "20–50",
      "50–100",
      "100–300",
      "Trên 300"
     ],
     "req": true,
     "other": false
    },
    {
     "type": "mc",
     "t": "Ở vòng lọc đầu, bạn đọc một CV trong bao lâu?",
     "c": [
      "Dưới 30 giây",
      "30 giây – 1 phút",
      "1–3 phút",
      "3–5 phút",
      "Trên 5 phút"
     ],
     "req": true,
     "other": false
    },
    {
     "type": "cb",
     "t": "Khi scan CV, bạn nhìn gì trước tiên? (tối đa 5)",
     "c": [
      "Chức danh hiện tại",
      "Số năm kinh nghiệm",
      "Các công ty đã làm",
      "Kỹ năng, công cụ",
      "Dự án cụ thể và kết quả",
      "Ngành",
      "Học vấn, trường",
      "Chứng chỉ",
      "Ngoại ngữ",
      "Địa điểm",
      "Thời gian làm ở mỗi nơi",
      "Mức lương mong muốn"
     ],
     "req": true,
     "other": false,
     "max": 5
    },
    {
     "type": "mc",
     "t": "Khi CV không nhắc tới một yêu cầu, bạn thường làm gì?",
     "c": [
      "Loại luôn",
      "Đánh giá thấp nhưng giữ lại",
      "Giữ lại và hỏi khi gọi sàng lọc",
      "Tuỳ vị trí"
     ],
     "req": true,
     "other": false
    }
   ]
  },
  {
   "t": "5. Tiêu chí chấm điểm",
   "h": "",
   "q": [
    {
     "type": "grid",
     "t": "Mỗi yếu tố quan trọng thế nào khi bạn đánh giá CV?",
     "rows": [
      "Số năm kinh nghiệm liên quan",
      "Kỹ năng chuyên môn",
      "Kinh nghiệm cùng ngành",
      "Dự án, kết quả đo được",
      "Chứng chỉ",
      "Bằng cấp, trường",
      "Ngoại ngữ",
      "Địa điểm sống / làm việc",
      "Độ ổn định (thời gian ở mỗi nơi)",
      "Thương hiệu công ty cũ",
      "Lương mong muốn",
      "Thời gian có thể đi làm"
     ],
     "cols": [
      "Không quan trọng",
      "Ít",
      "Trung bình",
      "Quan trọng",
      "Rất quan trọng"
     ],
     "req": true
    },
    {
     "type": "mc",
     "t": "Bạn có dùng bảng tiêu chí (scorecard) có trọng số không?",
     "c": [
      "Không, đánh giá theo cảm nhận",
      "Có danh sách tiêu chí, không có trọng số",
      "Có tiêu chí và trọng số",
      "Có, chấm từng tiêu chí trong ATS"
     ],
     "req": true,
     "other": false
    },
    {
     "type": "scale",
     "t": "Nếu máy chấm điểm CV và giải thích từng tiêu chí bằng trích dẫn từ CV, bạn tin điểm đó đến mức nào?",
     "lo": "Không tin",
     "hi": "Rất tin",
     "req": true
    },
    {
     "type": "cb",
     "t": "Bạn cần những điều kiện nào để dùng điểm do máy chấm?",
     "c": [
      "Thấy lý do ở từng tiêu chí",
      "Có trích dẫn nguyên văn từ CV",
      "Tự sửa được tiêu chí và trọng số",
      "Chạy lại ra cùng kết quả",
      "Máy không tự loại ứng viên",
      "CV được ẩn danh trước khi gửi AI",
      "Được công ty / pháp chế cho phép",
      "Tôi sẽ không dùng điểm do máy chấm"
     ],
     "req": true,
     "other": false,
     "max": null
    }
   ]
  },
  {
   "t": "6. Phỏng vấn",
   "h": "",
   "q": [
    {
     "type": "mc",
     "t": "Câu hỏi phỏng vấn được chuẩn bị thế nào?",
     "c": [
      "Mỗi người tự hỏi",
      "Có bộ câu hỏi gợi ý",
      "Bộ câu hỏi chuẩn cho mọi ứng viên cùng vị trí",
      "Câu hỏi chuẩn kèm thang chấm"
     ],
     "req": true,
     "other": false
    },
    {
     "type": "cb",
     "t": "Vấn đề lớn nhất ở khâu phỏng vấn (tối đa 3)",
     "c": [
      "Xếp lịch khó",
      "Đánh giá theo cảm tính",
      "Feedback chậm hoặc thiếu",
      "Người phỏng vấn không thống nhất",
      "Câu hỏi không liên quan hoặc nhạy cảm",
      "Ứng viên rút lui"
     ],
     "req": true,
     "other": true,
     "max": 3
    }
   ]
  },
  {
   "t": "7. Công bằng và dữ liệu",
   "h": "Câu trả lời ẩn danh. Bạn có thể chọn \"Không muốn trả lời\".",
   "q": [
    {
     "type": "mc",
     "t": "Bạn có từng nhận yêu cầu lọc ứng viên theo tuổi, giới tính, ngoại hình hoặc quê quán không?",
     "c": [
      "Chưa bao giờ",
      "Hiếm khi",
      "Thỉnh thoảng",
      "Thường xuyên",
      "Không muốn trả lời"
     ],
     "req": true,
     "other": false
    },
    {
     "type": "mc",
     "t": "Công ty bạn có quy định về việc đưa CV vào công cụ AI không?",
     "c": [
      "Có, cấm",
      "Có, chỉ cho phép công cụ được duyệt",
      "Không có quy định",
      "Không biết"
     ],
     "req": true,
     "other": false
    }
   ]
  },
  {
   "t": "8. Công cụ và mong muốn",
   "h": "",
   "q": [
    {
     "type": "cb",
     "t": "Nếu có một công cụ hỗ trợ, 3 tính năng bạn cần nhất (tối đa 3)",
     "c": [
      "Chấm và xếp hạng CV có giải thích",
      "Ẩn danh CV",
      "Kiểm tra JD",
      "Câu hỏi sàng lọc theo từng ứng viên",
      "Bộ câu hỏi phỏng vấn",
      "Tổng hợp feedback phỏng vấn",
      "Báo cáo tuyển dụng (funnel, nguồn, vùng)",
      "Xếp lịch phỏng vấn",
      "Soạn thư cho ứng viên"
     ],
     "req": true,
     "other": false,
     "max": 3
    },
    {
     "type": "para",
     "t": "Điều gì khiến bạn KHÔNG dùng một công cụ như vậy?",
     "req": false
    }
   ]
  }
 ]
};

function createSurvey() {
  var form = FormApp.create(SURVEY.title);
  form.setDescription(SURVEY.desc)
      .setCollectEmail(false)
      .setAllowResponseEdits(false)
      .setProgressBar(true)
      .setShowLinkToRespondAgain(false)
      .setConfirmationMessage(SURVEY.confirm);

  var consent = form.addMultipleChoiceItem();
  consent.setTitle(SURVEY.consent.q).setRequired(true)
         .setChoices([consent.createChoice(SURVEY.consent.yes, FormApp.PageNavigationType.CONTINUE),
                      consent.createChoice(SURVEY.consent.no, FormApp.PageNavigationType.SUBMIT)]);

  SURVEY.sections.forEach(function (s) {
    var page = form.addPageBreakItem().setTitle(s.t);
    if (s.h) page.setHelpText(s.h);
    s.q.forEach(function (q) { addQuestion(form, q); });
  });

  var sheet = SpreadsheetApp.create(SURVEY.title + ' (câu trả lời)');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());

  Logger.log('Link gửi người trả lời: ' + form.getPublishedUrl());
  Logger.log('Link chỉnh sửa form:   ' + form.getEditUrl());
  Logger.log('Bảng câu trả lời:     ' + sheet.getUrl());
}

function addQuestion(form, q) {
  var item;
  if (q.type === 'mc') {
    item = form.addMultipleChoiceItem().setChoiceValues(q.c).showOtherOption(!!q.other);
  } else if (q.type === 'cb') {
    item = form.addCheckboxItem().setChoiceValues(q.c).showOtherOption(!!q.other);
    if (q.max) {
      item.setValidation(FormApp.createCheckboxValidation()
          .setHelpText('Chọn tối đa ' + q.max + '.').requireSelectAtMost(q.max).build());
    }
  } else if (q.type === 'grid') {
    item = form.addGridItem().setRows(q.rows).setColumns(q.cols);
  } else if (q.type === 'scale') {
    item = form.addScaleItem().setBounds(1, 5).setLabels(q.lo, q.hi);
  } else if (q.type === 'para') {
    item = form.addParagraphTextItem();
  } else {
    item = form.addTextItem();
  }
  item.setTitle(q.t).setRequired(!!q.req);
}
