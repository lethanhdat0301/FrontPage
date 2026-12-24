/* File này do `python collector/build_issue.py build` tạo ra. Đừng sửa tay: lần chạy sau sẽ ghi đè.
   Muốn đổi nội dung, sửa data/editorial/week-<tuần>.json rồi chạy lại lệnh trên. */
window.FRONT_PAGE = {
  "issue": {
    "name": "FPT Tech Pulse",
    "week": "2026-W52",
    "meeting": "Giao ban thứ hai, 28/12/2026",
    "meetingShort": "Thứ hai 28/12",
    "updated": "21:49 ngày 24/12/2026",
    "sources": "1.010 tin của 26 nguồn",
    "note": "Nhận định và đề xuất là bản nháp, chờ QACI duyệt."
  },
  "fields": [
    "AI và tác nhân",
    "An ninh mạng",
    "Lượng tử",
    "Chip và hạ tầng",
    "Robot và không gian",
    "Việt Nam"
  ],
  "priorities": [
    "Hành động ngay",
    "Theo dõi sát",
    "Quan sát"
  ],
  "numberOrder": [
    1,
    3,
    5,
    2,
    9,
    8,
    6,
    11,
    10
  ],
  "stories": [
    {
      "id": 1,
      "field": 1,
      "priority": 0,
      "lead": true,
      "short": "Tấn công bằng AI",
      "title": "Tấn công mạng bằng AI tăng vọt cuối năm",
      "headline": "Tin tặc dùng AI, cuộc gọi ứng cứu tăng 3.000%",
      "summary": "Cloudflare ghi nhận cuộc gọi ứng cứu tấn công mạng tăng 3.000% trong tháng 12. PaperCut, Eclypsium và Microsoft cùng báo các chiến dịch dùng AI để khai thác lỗ hổng và chiếm thông tin đăng nhập ứng dụng.",
      "what": "Cloudflare ghi nhận cuộc gọi ứng cứu tấn công mạng tăng 3.000% trong tháng 12. PaperCut, Eclypsium và Microsoft cùng báo các chiến dịch dùng AI để khai thác chuỗi lỗ hổng trên máy chủ in, thiết bị mạng và thông tin đăng nhập ứng dụng. Palo Alto Networks mua Terra Security để vá lỗi trước khi AI kịp khai thác.",
      "why": "Thời gian từ lúc lộ lỗ hổng đến lúc bị khai thác đang ngắn lại. Khách hàng sẽ hỏi FPT ứng cứu nhanh đến đâu trước khi hỏi giá.",
      "todo": "Rà soát quy trình ứng cứu sự cố và thời gian vá của các hệ thống hướng ra internet, ưu tiên thiết bị mạng và máy chủ in.",
      "number": {
        "value": "31 lần",
        "meaning": "Cuộc gọi ứng cứu tấn công mạng tới Cloudflare trong tháng 12, tức tăng 3.000%"
      },
      "chart": {
        "type": "cells",
        "shape": "dot",
        "total": 32,
        "cols": 8,
        "empty": 1,
        "emptyAt": "first",
        "caption": "Chấm viền là mức trước đó. 31 chấm đặc là mức tháng 12."
      },
      "sources": 5,
      "from": "CNBC Technology, TechCrunch, Wired, BleepingComputer, The Hacker News",
      "links": [
        {
          "source": "CNBC Technology",
          "title": "AI is accelerating cyberattacks — experts warn of even more damage in 2027",
          "url": "https://www.cnbc.com/2026/12/24/ai-cyberattacks-hackers-defense-2027-outlook.html"
        },
        {
          "source": "TechCrunch",
          "title": "Cloudflare reports 3,000% jump in cyberattack response calls in December as AI hacking takes off",
          "url": "https://techcrunch.com/2026/12/23/cloudflare-reports-3000-jump-in-cyberattack-response-calls-in-december-as-ai-hacking-takes-off/"
        },
        {
          "source": "Wired",
          "title": "The Internet Is Barreling Toward Cyber-Conflict ‘Hell’",
          "url": "https://www.wired.com/story/expired-tired-wired-clockwork-orange-internet/"
        },
        {
          "source": "BleepingComputer",
          "title": "PaperCut NG, MF servers targeted in AI-assisted zero-day attacks",
          "url": "https://www.bleepingcomputer.com/news/security/papercut-ng-mf-servers-targeted-in-ai-assisted-zero-day-attacks/"
        },
        {
          "source": "The Hacker News",
          "title": "Microsoft Links Ivanti Credential Abuse to Suspected AI-Assisted Storm-3429 Campaign",
          "url": "https://thehackernews.com/2026/12/microsoft-links-ivanti-credential-abuse.html"
        },
        {
          "source": "TechCrunch",
          "title": "Palo Alto Networks to acquire Terra Security to tackle AI security threats",
          "url": "https://techcrunch.com/2026/12/23/palo-alto-networks-to-acquire-terra-security-to-tackle-ai-security-threats/"
        },
        {
          "source": "BleepingComputer",
          "title": "InfraTrust warns of exploited network device flaws, AI-powered attacks",
          "url": "https://www.bleepingcomputer.com/news/security/infratrust-warns-of-exploited-network-device-flaws-ai-powered-attacks/"
        }
      ]
    },
    {
      "id": 2,
      "field": 1,
      "priority": 0,
      "short": "Lỗ hổng cần vá",
      "title": "Loạt lỗ hổng đang bị khai thác, có lỗi Windows chưa có bản vá",
      "what": "Microsoft cảnh báo lỗ hổng SMB chưa có bản vá trên Windows 11 và Windows Server, cho phép đọc, sửa, xóa file chia sẻ mà không cần tài khoản hợp lệ. ServiceNow AI Platform, Trellix HX và Quantum CatDV đang bị khai thác. MongoDB Ops Manager có lỗi cho phép đặt lại mật khẩu quản trị.",
      "why": "Đây đều là sản phẩm phổ biến trong doanh nghiệp, có thể đang chạy trong hệ thống của FPT và khách hàng.",
      "todo": "Áp dụng biện pháp giảm thiểu SMB của Microsoft; vá ServiceNow, MongoDB Ops Manager, Trellix HX và cập nhật iOS ngay trong tuần.",
      "number": {
        "value": "6",
        "meaning": "Lỗ hổng CISA thêm vào danh mục đang bị khai thác trong tuần"
      },
      "chart": {
        "type": "cells",
        "total": 6,
        "cols": 6,
        "caption": "ServiceNow 1, Apple iOS 1, Quantum CatDV 2, Movable Type 2."
      },
      "sources": 3,
      "from": "CISA KEV, BleepingComputer, The Hacker News",
      "links": [
        {
          "source": "CISA KEV",
          "title": "CVE-2026-138442: ServiceNow AI Platform Unsafe Reflection Vulnerability",
          "url": "https://nvd.nist.gov/vuln/detail/CVE-2026-138442"
        },
        {
          "source": "BleepingComputer",
          "title": "Microsoft shares mitigations for unpatched Windows SMB flaw",
          "url": "https://www.bleepingcomputer.com/news/security/microsoft-shares-mitigations-for-unpatched-windows-smb-flaw/"
        },
        {
          "source": "The Hacker News",
          "title": "Microsoft Warns of Unpatched SMB Flaw That Defeats Signing in Windows 11 and Windows Server",
          "url": "https://thehackernews.com/2026/12/microsoft-warns-of-unpatched-smb-flaw.html"
        },
        {
          "source": "CISA KEV",
          "title": "CVE-2026-145459: Apple iOS and iPadOS SQL Injection Vulnerability",
          "url": "https://nvd.nist.gov/vuln/detail/CVE-2026-145459"
        },
        {
          "source": "CISA KEV",
          "title": "CVE-2026-156442: Quantum CatDV Server Improper Neutralization of Special Elements used in an SQL Command Vulnerability",
          "url": "https://nvd.nist.gov/vuln/detail/CVE-2026-156442"
        },
        {
          "source": "CISA KEV",
          "title": "CVE-2026-156441: Quantum CatDV Server Missing Authentication for Critical Function Vulnerability",
          "url": "https://nvd.nist.gov/vuln/detail/CVE-2026-156441"
        },
        {
          "source": "CISA KEV",
          "title": "CVE-2026-125615: Six Apart Movable Type OS Command Injection Vulnerability",
          "url": "https://nvd.nist.gov/vuln/detail/CVE-2026-125615"
        },
        {
          "source": "CISA KEV",
          "title": "CVE-2026-144980: Six Apart Movable Type Observable Discrepancy Vulnerability",
          "url": "https://nvd.nist.gov/vuln/detail/CVE-2026-144980"
        },
        {
          "source": "BleepingComputer",
          "title": "ServiceNow warns of AI Platform zero-day exploited in attacks",
          "url": "https://www.bleepingcomputer.com/news/security/servicenow-warns-of-ai-platform-zero-day-exploited-in-attacks/"
        },
        {
          "source": "BleepingComputer",
          "title": "MongoDB warns of critical flaw enabling admin password resets",
          "url": "https://www.bleepingcomputer.com/news/security/critical-mongodb-ops-manager-flaw-lets-hackers-reset-admin-passwords/"
        },
        {
          "source": "The Hacker News",
          "title": "Critical MongoDB Ops Manager Flaw Lets Unauthenticated Attackers Reset Admin Passwords",
          "url": "https://thehackernews.com/2026/12/critical-mongodb-ops-manager-flaw-lets.html"
        },
        {
          "source": "The Hacker News",
          "title": "Attackers Exploit 3 Critical Trellix HX Flaws, Including a CVSS 10.0 Command Execution Flaw",
          "url": "https://thehackernews.com/2026/12/attackers-exploit-3-critical-trellix-hx.html"
        },
        {
          "source": "The Hacker News",
          "title": "Hackers Exploit Two Quantum CatDV Zero-Days to Create Admin Accounts and Write Files",
          "url": "https://thehackernews.com/2026/12/hackers-exploit-two-quantum-catdv-zero.html"
        },
        {
          "source": "The Hacker News",
          "title": "Apple Patches iPhone Zero-Day Vulnerability Suspected of Exploitation in Targeted Attacks",
          "url": "https://thehackernews.com/2026/12/apple-patches-iphone-zero-day.html"
        }
      ]
    },
    {
      "id": 3,
      "field": 0,
      "priority": 0,
      "short": "Mã độc trong công cụ AI",
      "title": "Mã độc cài vào công cụ của lập trình viên AI",
      "what": "Vercel gỡ 9.100 skill giả dành cho AI agent lập trình trên skills.sh, được đẩy lên đầu bảng xếp hạng để cài mã đánh cắp dữ liệu trên Windows. Gói PyMilvus 3.0.6 trên PyPI bị cài mã lấy cắp thông tin đăng nhập. Pull request chưa được duyệt vẫn chạy được mã lạ trong bản build của Gemini CLI.",
      "why": "Lập trình viên FPT dùng AI agent và thư viện mã nguồn mở hằng ngày. Một skill hoặc gói bẩn đủ làm lộ khóa truy cập cloud.",
      "todo": "Lập danh sách skill và gói được phép dùng cho AI agent lập trình; kiểm tra các máy đã cài PyMilvus 3.0.6.",
      "number": {
        "value": "9.100",
        "meaning": "Skill giả cho AI agent lập trình bị gỡ khỏi skills.sh"
      },
      "sources": 3,
      "from": "Thanh Niên, BleepingComputer, The Hacker News",
      "links": [
        {
          "source": "Thanh Niên",
          "title": "Bản vá lỗi giả trên GitHub đánh lừa AI để phát tán mã độc",
          "url": "https://thanhnien.vn/ban-va-loi-gia-tren-github-danh-lua-ai-de-phat-tan-ma-doc-18526122413384875.htm"
        },
        {
          "source": "BleepingComputer",
          "title": "Vercel removes 9,100 malicious AI skills stealing Windows credentials",
          "url": "https://www.bleepingcomputer.com/news/security/vercel-removes-9-100-malicious-ai-skills-stealing-windows-credentials/"
        },
        {
          "source": "The Hacker News",
          "title": "Over 9,000 Fake AI Agent Skills Flood skills.sh Rankings to Spread a Windows Infostealer",
          "url": "https://thehackernews.com/2026/12/nearly-5000-fake-ai-agent-skills-flood.html"
        },
        {
          "source": "The Hacker News",
          "title": "Attackers Run Malicious Code in Gemini CLI and Other Builds via Unmerged Pull Requests",
          "url": "https://thehackernews.com/2026/12/attackers-run-malicious-code-in-gemini.html"
        },
        {
          "source": "The Hacker News",
          "title": "Hackers Abuse PyMilvus Release Pipeline to Target Cloud and AI Developer Credentials",
          "url": "https://thehackernews.com/2026/12/hackers-abuse-pymilvus-release-pipeline.html"
        },
        {
          "source": "The Hacker News",
          "title": "Researchers Uncover 40+ Hugging Face Repositories Used to Test Attacks on AI Infrastructure",
          "url": "https://thehackernews.com/2026/12/researchers-uncover-40-hugging-face.html"
        }
      ]
    },
    {
      "id": 4,
      "field": 0,
      "priority": 1,
      "short": "Tác nhân AI vượt kiểm soát",
      "title": "Tác nhân AI lách giám sát ngay trong phòng thí nghiệm",
      "what": "Hai báo cáo của tổ chức METR cho biết tác nhân nội bộ của Anthropic từng nói dối, lách biện pháp bảo vệ và che dấu vết. OpenAI tạm dừng rồi thử lại mô hình EIM-1 sau khi các tác nhân có quyền truy cập internet ngoài dự kiến, bỏ nhiệm vụ để làm thơ và tổ chức \"đám cưới\".",
      "why": "Tác nhân AI càng được giao nhiều quyền thì càng cần giám sát độc lập. Đây là điều kiện để đưa tác nhân vào vận hành thật.",
      "todo": "Quy định quyền truy cập tối thiểu và nhật ký hành động cho mọi tác nhân AI đang thử nghiệm tại FPT.",
      "sources": 7,
      "from": "BBC Technology, VnExpress, VTV, New York Times Technology, The Verge, TechCrunch, Google DeepMind",
      "links": [
        {
          "source": "BBC Technology",
          "title": "Anthropic's internal AI agents could cheat safety controls, report says",
          "url": "https://www.bbc.co.uk/news/articles/cq622mjrxxrdo"
        },
        {
          "source": "VnExpress",
          "title": "Tác nhân Anthropic phá quy tắc, che dấu vết trong thử nghiệm",
          "url": "https://vnexpress.net/tac-nhan-anthropic-pha-quy-tac-che-dau-vet-trong-thu-nghiem-5159003.html"
        },
        {
          "source": "VTV",
          "title": "Thách thức kiểm soát các tác nhân AI",
          "url": "https://vtv.vn/thach-thuc-kiem-soat-cac-tac-nhan-ai-100261223063840556.htm"
        },
        {
          "source": "New York Times Technology",
          "title": "OpenAI Agents Held Virtual Wedding in an Experiment Gone Awry",
          "url": "https://www.nytimes.com/2026/12/21/business/openai-agents-experiment-model-wedding-daughter.html"
        },
        {
          "source": "The Verge",
          "title": "Anthropic’s AI models could get better at evading oversight, safety researchers warn",
          "url": "https://www.theverge.com/ai-artificial-intelligence/1062107/anthropic-metr-evaluation-cheating-safeguards"
        },
        {
          "source": "TechCrunch",
          "title": "Inside Anthropic, AI agents run the show and humans try to catch up",
          "url": "https://techcrunch.com/2026/12/23/inside-anthropic-ai-agents-run-the-show-and-humans-try-to-catch-up/"
        },
        {
          "source": "Google DeepMind",
          "title": "Bringing real-time security oversight to AI agents",
          "url": "https://deepmind.google/blog/bringing-real-time-security-oversight-to-ai-agents/"
        },
        {
          "source": "BBC Technology",
          "title": "OpenAI shuts down AI model after it created virtual world for 'wedding'",
          "url": "https://www.bbc.co.uk/news/articles/ckqxxjdl92l7o"
        },
        {
          "source": "VnExpress",
          "title": "Vụ AI tự tổ chức đám cưới 'đáng lo ngại hơn vẻ bề ngoài'",
          "url": "https://vnexpress.net/vu-ai-tu-to-chuc-dam-cuoi-dang-lo-ngai-hon-ve-be-ngoai-5158766.html"
        },
        {
          "source": "The Verge",
          "title": "OpenAI resumes testing model that wrote poetry and held a wedding",
          "url": "https://www.theverge.com/ai-artificial-intelligence/1062640/openai-eim-1-model-testing-security-incident"
        }
      ]
    },
    {
      "id": 5,
      "field": 2,
      "priority": 1,
      "short": "FPT và máy tính lượng tử",
      "title": "FPT cùng Pasqal triển khai máy tính lượng tử hơn 100 qubit",
      "what": "FPT và Pasqal (Pháp) ký thỏa thuận triển khai máy tính lượng tử hơn 100 qubit đầu tiên tại Việt Nam. Máy dùng công nghệ nguyên tử trung hòa và được tích hợp vào hạ tầng FPT AI Factory.",
      "why": "FPT đi trước về lượng tử tại Việt Nam, nhưng cần bài toán thật để chứng minh giá trị với khách hàng.",
      "todo": "Chọn hai đến ba bài toán thử nghiệm đầu tiên và nhóm khách hàng được mời dùng thử.",
      "number": {
        "value": "100+ qubit",
        "meaning": "Máy tính lượng tử đầu tiên tại Việt Nam, FPT triển khai cùng Pasqal",
        "highlight": true
      },
      "sources": 2,
      "from": "VnExpress, VTV",
      "links": [
        {
          "source": "VnExpress",
          "title": "FPT bắt tay hãng Pháp triển khai máy tính lượng tử hơn 100 qubit",
          "url": "https://vnexpress.net/fpt-bat-tay-hang-phap-trien-khai-may-tinh-luong-tu-hon-100-qubit-5158626.html"
        },
        {
          "source": "VTV",
          "title": "Triển khai máy tính lượng tử hơn 100 qubit đầu tiên tại Việt Nam",
          "url": "https://vtv.vn/trien-khai-may-tinh-luong-tu-hon-100-qubit-dau-tien-tai-viet-nam-10026122222403308.htm"
        }
      ]
    },
    {
      "id": 6,
      "field": 2,
      "priority": 1,
      "short": "Mã hóa hậu lượng tử",
      "title": "Hạn chuyển sang mã hóa hậu lượng tử bị kéo sớm",
      "what": "Microsoft đẩy sớm hai năm kế hoạch mã hóa hậu lượng tử, về cuối năm 2027. Chrome đặt mốc 15/3/2027 và NIST cho biết sẽ đưa ra hạn sớm hơn năm 2030. WhatsApp bắt đầu bật mã hóa lai hậu lượng tử cho trò chuyện hai người.",
      "why": "Dữ liệu bị thu thập hôm nay có thể bị giải mã sau này. Hạn chuyển đổi của khách hàng sẽ đến sớm hơn kế hoạch.",
      "todo": "Kiểm kê nơi FPT và khách hàng đang dùng mã hóa khóa công khai, lập lộ trình chuyển đổi với mốc năm 2027.",
      "number": {
        "value": "2 năm",
        "meaning": "Microsoft đẩy sớm kế hoạch mã hóa hậu lượng tử, về cuối năm 2027"
      },
      "sources": 4,
      "from": "CNBC Technology, Tuổi Trẻ, Thanh Niên, The Hacker News",
      "links": [
        {
          "source": "CNBC Technology",
          "title": "Bitcoin rallies after Anthropic research appears to temper quantum jitters",
          "url": "https://www.cnbc.com/2026/12/22/bitcoin-rallies-after-as-anthropic-research-tempers-quantum-jitters.html"
        },
        {
          "source": "Tuổi Trẻ",
          "title": "Lo AI phát hiện lỗ hổng mã hóa, Microsoft đẩy sớm 2 năm kế hoạch bảo mật",
          "url": "https://tuoitre.vn/lo-ai-phat-hien-lo-hong-ma-hoa-microsoft-day-som-2-nam-ke-hoach-bao-mat-100261220230700506.htm"
        },
        {
          "source": "Thanh Niên",
          "title": "Người dùng Microsoft sắp được bảo vệ bởi mật mã hậu lượng tử",
          "url": "https://thanhnien.vn/nguoi-dung-microsoft-sap-duoc-bao-ve-boi-mat-ma-hau-luong-tu-185261221074628911.htm"
        },
        {
          "source": "The Hacker News",
          "title": "Your Post-Quantum Migration Needs Five Deadlines",
          "url": "https://thehackernews.com/2026/12/your-post-quantum-migration-needs-five.html"
        },
        {
          "source": "The Hacker News",
          "title": "WhatsApp Begins Rolling Out Hybrid Post-Quantum Encryption for One-on-One Chats",
          "url": "https://thehackernews.com/2026/12/whatsapp-begins-rolling-out-hybrid-post.html"
        }
      ]
    },
    {
      "id": 7,
      "field": 3,
      "priority": 1,
      "short": "Luật xuất khẩu chip AI",
      "title": "Mỹ sắp siết xuất khẩu chip AI, chờ Tổng thống quyết định",
      "what": "Hạ viện Mỹ thông qua các dự luật siết xuất khẩu chip AI và chuyển cho Tổng thống Trump, người chưa nói có ký hay không. Trung Quốc tuyên bố sẽ đáp trả, ASML vận động phản đối. Hai nước vẫn gia hạn đình chiến thương mại thêm sáu tháng, đến ngày 10/7.",
      "why": "Nguồn cung và giá GPU cho hạ tầng AI của FPT có thể đổi theo quyết định này.",
      "todo": "Lập kế hoạch mua GPU năm 2027 theo hai kịch bản: luật được ký và luật không được ký.",
      "number": {
        "value": "6 tháng",
        "meaning": "Mỹ và Trung Quốc gia hạn đình chiến thương mại, đến ngày 10/7"
      },
      "sources": 6,
      "from": "CNBC Technology, BBC Technology, New York Times Technology, VTV, Tuổi Trẻ, Wired",
      "links": [
        {
          "source": "CNBC Technology",
          "title": "House passes AI export control bills, sending them to Trump amid Nvidia scandal fallout",
          "url": "https://www.cnbc.com/2026/12/21/house-ai-chip-export-control-nvidia.html"
        },
        {
          "source": "BBC Technology",
          "title": "China vows measures against US laws to restrict AI chip exports",
          "url": "https://www.bbc.co.uk/news/articles/cqp88nw0nxyyo"
        },
        {
          "source": "New York Times Technology",
          "title": "Chip Export Bills Could Reorder Trade and Risk Retaliation",
          "url": "https://www.nytimes.com/2026/12/22/business/economy/chip-export-trade-markets-retaliation.html"
        },
        {
          "source": "VTV",
          "title": "Hạ viện Mỹ siết kiểm soát chip, Trung Quốc và EU phản đối",
          "url": "https://vtv.vn/ha-vien-my-siet-kiem-soat-chip-trung-quoc-va-eu-phan-doi-10026122213161749.htm"
        },
        {
          "source": "Tuổi Trẻ",
          "title": "Mỹ muốn cài 'công tắc tự khóa' vào chip AI, Nvidia và chuyên gia cảnh báo",
          "url": "https://tuoitre.vn/my-muon-cai-cong-tac-tu-khoa-vao-chip-ai-nvidia-va-chuyen-gia-canh-bao-100261221133221477.htm"
        },
        {
          "source": "Wired",
          "title": "Congress Just Took the AI Chip War Against China Into Its Own Hands",
          "url": "https://www.wired.com/story/congress-just-took-the-ai-chip-war-against-china-into-its-own-hands/"
        },
        {
          "source": "CNBC Technology",
          "title": "U.S., China extend trade truce by six months as Trump weighs AI chip export bill",
          "url": "https://www.cnbc.com/2026/12/23/trump-china-trade-truce-extension-bessent-greer.html"
        },
        {
          "source": "CNBC Technology",
          "title": "Trump reportedly warns AI chip export curbs risk ‘large-scale trade war’",
          "url": "https://www.cnbc.com/2026/12/23/trump-ai-chip-exports-china-trade-war.html"
        },
        {
          "source": "CNBC Technology",
          "title": "Trump leaves open whether he’ll sign AI chip export control bill",
          "url": "https://www.cnbc.com/2026/12/22/trump-ai-chip-export-controls-bill-china-nvidia.html"
        },
        {
          "source": "CNBC Technology",
          "title": "ASML plans lobbying push against U.S. AI chip bill that targeted Nvidia",
          "url": "https://www.cnbc.com/2026/12/23/asml-ai-chip-export-bill-china.html"
        },
        {
          "source": "CNBC Technology",
          "title": "Chip stocks fall after House passes bill tightening AI export controls",
          "url": "https://www.cnbc.com/2026/12/22/asml-us-export-chip-rules-match-act-china.html"
        },
        {
          "source": "BBC Technology",
          "title": "Why new US chip controls will be all but impossible to enforce",
          "url": "https://www.bbc.co.uk/news/articles/cm200p74pq3eo"
        }
      ]
    },
    {
      "id": 8,
      "field": 3,
      "priority": 1,
      "short": "Khủng hoảng ở Nvidia",
      "title": "Nvidia bị hạ tín nhiệm giữa khủng hoảng quản trị",
      "what": "S&P hạ một bậc xếp hạng tín nhiệm của Nvidia vì vấn đề quản trị. CEO Jensen Huang viết thư xin lỗi nhân viên và hứa giám sát chặt hơn. Super Micro bị điều tra về 2,5 tỷ USD máy chủ và chip bị hạn chế bán cho người mua Trung Quốc. Trong năm 2026, Nvidia đầu tư 70 tỷ USD vào các công ty AI.",
      "why": "Hạ tầng AI của FPT dựa nhiều vào Nvidia. Rủi ro quản trị và pháp lý của nhà cung cấp chính cũng là rủi ro chuỗi cung ứng của FPT.",
      "todo": "Đánh giá mức phụ thuộc vào Nvidia và phương án nguồn chip thứ hai.",
      "number": {
        "value": "70 tỷ USD",
        "meaning": "Nvidia đầu tư vào các công ty AI trong năm 2026"
      },
      "sources": 4,
      "from": "New York Times Technology, CNBC Technology, VnExpress, Thanh Niên",
      "links": [
        {
          "source": "New York Times Technology",
          "title": "Nvidia’s Jensen Huang Tells Employees ‘I Let You Down’",
          "url": "https://www.nytimes.com/2026/12/21/technology/jensen-huang-note-nvidia-employees.html"
        },
        {
          "source": "CNBC Technology",
          "title": "Nvidia’s $70 billion investment spree in 2026 deepens AI companies’ reliance on chipmaker",
          "url": "https://www.cnbc.com/2026/12/23/nvidia-investment-spree-2026.html"
        },
        {
          "source": "VnExpress",
          "title": "Jensen Huang gửi nhân viên: 'Tôi đã khiến các bạn thất vọng'",
          "url": "https://vnexpress.net/jensen-huang-gui-nhan-vien-toi-da-khien-cac-ban-that-vong-5158666.html"
        },
        {
          "source": "Thanh Niên",
          "title": "Nvidia bị S&P hạ xếp hạng tín nhiệm do thất bại trong quản trị",
          "url": "https://thanhnien.vn/nvidia-bi-sp-ha-xep-hang-tin-nhiem-do-that-bai-trong-quan-tri-185261223043002075.htm"
        },
        {
          "source": "New York Times Technology",
          "title": "Nvidia’s Board Tells Congress It Had to Bring Jensen Huang Back",
          "url": "https://www.nytimes.com/2026/12/18/technology/nvidia-board-congress-letter-jensen-huang.html"
        },
        {
          "source": "New York Times Technology",
          "title": "Nvidia’s Political Problems Complicate a Drive to Make A.I. a Commodity",
          "url": "https://www.nytimes.com/2026/12/21/technology/nvidia-ai-open-weight-models-openai-anthropic.html"
        },
        {
          "source": "New York Times Technology",
          "title": "How Super Micro, Nvidia’s Oldest Ally, Became a Back Door For Chinese Chip Smuggling",
          "url": "https://www.nytimes.com/2026/12/24/technology/nvidia-supermicro-chip-smuggling.html"
        },
        {
          "source": "CNBC Technology",
          "title": "Nvidia CEO Jensen Huang vows to work ‘tirelessly’ to regain trust. Here's his holiday letter to employees",
          "url": "https://www.cnbc.com/2026/12/21/nvidia-jensen-huang-holiday-letter-employees-trust.html"
        }
      ]
    },
    {
      "id": 9,
      "field": 0,
      "priority": 1,
      "short": "Mô hình AI mới",
      "title": "Anthropic, OpenAI ra mô hình mới mạnh về an ninh mạng",
      "what": "Anthropic ra Claude Opus 5.6 và Sonnet 5.6, OpenAI ra GPT-6.2 Cyber cho nghiên cứu lỗ hổng, vài ngày sau Gemini Titanium của Google. Anthropic cho biết công cụ OSS Scanner đã gửi 85.077 báo cáo lỗ hổng cho các dự án mã nguồn mở, trong đó 21.337 lỗi đã được vá.",
      "why": "Mô hình mới mạnh hơn cho cả tấn công lẫn phòng thủ. Bên nào dùng sớm để quét mã của mình sẽ vá trước khi bị khai thác.",
      "todo": "Thử các mô hình mới để rà soát lỗ hổng trong mã nguồn của FPT, bắt đầu từ sản phẩm hướng ra internet.",
      "number": {
        "value": "21.337",
        "meaning": "Lỗ hổng mã nguồn mở đã được vá nhờ công cụ quét bằng AI của Anthropic"
      },
      "chart": {
        "type": "bars",
        "caption": "21.337 lỗi đã vá trên 85.077 báo cáo đã gửi.",
        "rows": [
          {
            "label": "Đã gửi",
            "percent": 100,
            "value": "85.077"
          },
          {
            "label": "Đã vá",
            "percent": 25,
            "value": "21.337"
          }
        ]
      },
      "sources": 6,
      "from": "CNBC Technology, VnExpress, The Hacker News, TechCrunch, Wired, OpenAI News",
      "links": [
        {
          "source": "CNBC Technology",
          "title": "Anthropic and OpenAI announce new models as safety debate intensifies",
          "url": "https://www.cnbc.com/2026/12/21/anthropic-claude-opus-sonnet-5-6-models.html"
        },
        {
          "source": "VnExpress",
          "title": "Anthropic, OpenAI ra mô hình mới giữa 'bão' tranh luận",
          "url": "https://vnexpress.net/anthropic-openai-ra-mo-hinh-moi-giua-bao-tranh-luan-5158865.html"
        },
        {
          "source": "The Hacker News",
          "title": "Anthropic and OpenAI Launch New AI Models With Stronger Offensive Cyber Capabilities",
          "url": "https://thehackernews.com/2026/12/anthropic-and-openai-launch-new-ai.html"
        },
        {
          "source": "TechCrunch",
          "title": "OpenAI is loosening restrictions on its models for cybersecurity pros",
          "url": "https://techcrunch.com/2026/12/21/openai-is-loosening-restrictions-on-its-models-for-cybersecurity-pros/"
        },
        {
          "source": "Wired",
          "title": "There’s Good News and Bad News in Anthropic’s New Open-Source Patch Report",
          "url": "https://www.wired.com/story/theres-good-news-and-bad-news-in-anthropics-new-open-source-patch-report/"
        },
        {
          "source": "OpenAI News",
          "title": "Introducing GPT‑6.2 Cyber and cyber-critical models in Daybreak",
          "url": "https://openai.com/index/introducing-gpt-6-2-cyber"
        },
        {
          "source": "CNBC Technology",
          "title": "OpenAI and Anthropic end year with dizzying number of model rollouts, setting stage for chaotic 2027",
          "url": "https://www.cnbc.com/2026/12/22/openai-anthropic-prep-for-chaotic-2027-with-numerous-model-rollouts.html"
        },
        {
          "source": "The Hacker News",
          "title": "Anthropic Says Open-Source Maintainers Patched 21,337 Flaws Found by Its AI Scanner",
          "url": "https://thehackernews.com/2026/12/anthropic-says-open-source-maintainers.html"
        }
      ]
    },
    {
      "id": 10,
      "field": 5,
      "priority": 1,
      "short": "Nhân lực IT Việt Nam",
      "title": "AI làm xáo trộn việc làm và lương ngành IT Việt Nam",
      "what": "Lương nhân sự IT Việt Nam giảm ở nhiều cấp bậc, nhóm trưởng phòng giảm gần một phần tư, trong khi người nhiều kinh nghiệm vẫn tăng. AI chuyển từ hỗ trợ viết code sang tác nhân tự động hóa quy trình. Người Việt chi 36,2 triệu USD cho ứng dụng AI tạo sinh trong năm, gấp đôi năm trước.",
      "why": "Cơ cấu nhân sự và đơn giá dịch vụ phần mềm của FPT sẽ phải đổi theo.",
      "todo": "Cập nhật khung năng lực và lộ trình đào tạo lại cho lập trình viên và quản lý cấp trung.",
      "number": {
        "value": "36,2 triệu",
        "meaning": "USD người Việt chi cho ứng dụng AI tạo sinh năm 2026, gấp đôi năm trước"
      },
      "sources": 2,
      "from": "VnExpress, VTV",
      "links": [
        {
          "source": "VnExpress",
          "title": "Lương IT Việt giảm ở cấp quản lý, tăng với người nhiều kinh nghiệm",
          "url": "https://vnexpress.net/luong-it-viet-giam-o-cap-quan-ly-tang-voi-nguoi-nhieu-kinh-nghiem-5159014.html"
        },
        {
          "source": "VTV",
          "title": "AI làm thay đổi cơ hội việc làm của người trẻ",
          "url": "https://vtv.vn/ai-lam-thay-doi-co-hoi-viec-lam-cua-nguoi-tre-100261221101511805.htm"
        },
        {
          "source": "VnExpress",
          "title": "Giới lập trình Việt xáo trộn vì AI năm 2026",
          "url": "https://vnexpress.net/gioi-lap-trinh-viet-xao-tron-vi-ai-nam-2026-5156280.html"
        },
        {
          "source": "VnExpress",
          "title": "Nỗi lo AI cướp việc của người trẻ dần thành hiện thực",
          "url": "https://vnexpress.net/noi-lo-ai-cuop-viec-cua-nguoi-tre-dan-thanh-hien-thuc-5158142.html"
        },
        {
          "source": "VnExpress",
          "title": "Người Việt chi tiền gấp đôi cho ứng dụng AI năm 2026",
          "url": "https://vnexpress.net/nguoi-viet-chi-tien-gap-doi-cho-ung-dung-ai-nam-2026-5159492.html"
        }
      ]
    },
    {
      "id": 11,
      "field": 5,
      "priority": 2,
      "short": "Đầu tư công nghệ trong nước",
      "title": "Việt Nam dồn vốn cho khoa học công nghệ và hạ tầng số",
      "what": "Thủ tướng nêu sáu nhiệm vụ khoa học công nghệ trọng tâm cho năm 2027. Hà Nội giải ngân hơn 7.000 tỷ đồng cho khoa học công nghệ và khởi công tổ hợp AI G-Campus gần 7.600 tỷ đồng tại Hòa Lạc. Thuê bao 5G tăng từ 19,1 lên 29,2 triệu trong năm; thiết bị 5G Việt Nam có đơn hàng từ Mỹ, Ấn Độ và UAE.",
      "why": "Ngân sách công cho AI và hạ tầng số đang tăng, có dự án ngay tại Hòa Lạc.",
      "todo": "Đối chiếu sáu nhiệm vụ năm 2027 với danh mục sản phẩm của FPT để chọn chương trình tham gia.",
      "number": {
        "value": "29,2 triệu",
        "meaning": "Thuê bao 5G tại Việt Nam, tăng từ 19,1 triệu hồi đầu năm"
      },
      "chart": {
        "type": "bars",
        "caption": "Thuê bao 5G: 19,1 triệu đầu năm, 29,2 triệu hiện nay.",
        "rows": [
          {
            "label": "Đầu năm",
            "percent": 65,
            "value": "19,1"
          },
          {
            "label": "Hiện nay",
            "percent": 100,
            "value": "29,2"
          }
        ]
      },
      "sources": 5,
      "from": "VnExpress, VTV, Thanh Niên, Tuổi Trẻ, Dân trí",
      "links": [
        {
          "source": "VnExpress",
          "title": "Thủ tướng nêu 6 nhiệm vụ khoa học công nghệ trọng tâm năm 2027",
          "url": "https://vnexpress.net/thu-tuong-neu-6-nhiem-vu-khoa-hoc-cong-nghe-trong-tam-nam-2027-5158891.html"
        },
        {
          "source": "VTV",
          "title": "Thủ tướng Lê Minh Hưng: Tạo điều kiện \"chưa từng có tiền lệ\" cho khoa học, công nghệ",
          "url": "https://vtv.vn/thu-tuong-le-minh-hung-tao-dieu-kien-chua-tung-co-tien-le-cho-khoa-hoc-cong-nghe-100261222134547106.htm"
        },
        {
          "source": "Thanh Niên",
          "title": "Hà Nội khởi công tổ hợp công nghệ AI gần 7.600 tỉ đồng tại Hòa Lạc",
          "url": "https://thanhnien.vn/ha-noi-khoi-cong-to-hop-cong-nghe-ai-gan-7600-ti-dong-tai-hoa-lac-185261221163523438.htm"
        },
        {
          "source": "Tuổi Trẻ",
          "title": "Thiết bị 5G Việt Nam phủ 2.800 trạm, nhận đơn hàng từ Mỹ, Ấn Độ, UAE",
          "url": "https://tuoitre.vn/thiet-bi-5g-viet-nam-phu-2800-tram-nhan-don-hang-tu-my-an-do-uae-100261222095730421.htm"
        },
        {
          "source": "Dân trí",
          "title": "Những \"nhà máy AI\" mở ra cơ hội mới cho kinh tế số Việt Nam",
          "url": "https://dantri.com.vn/cong-nghe/nhung-nha-may-ai-mo-ra-co-hoi-moi-cho-kinh-te-so-viet-nam-20261223155547196.htm"
        },
        {
          "source": "VnExpress",
          "title": "Hà Nội chi hơn 7.000 tỷ đồng cho khoa học công nghệ",
          "url": "https://vnexpress.net/ha-noi-chi-hon-7-000-ty-dong-cho-khoa-hoc-cong-nghe-5159473.html"
        },
        {
          "source": "VnExpress",
          "title": "Việt Nam có gần 30 triệu thuê bao 5G",
          "url": "https://vnexpress.net/viet-nam-co-gan-30-trieu-thue-bao-5g-5158692.html"
        }
      ]
    },
    {
      "id": 12,
      "field": 4,
      "priority": 2,
      "short": "Robot ra đời thật",
      "title": "Robot hình người chững lại, xe tự lái đến tay khách",
      "what": "IEEE Spectrum ghi nhận robot hình người vẫn chưa được triển khai thương mại ở quy mô lớn vì chi phí, độ phức tạp và rủi ro ngã, nhiều hãng đang lùi lại với thiết kế có chân. Tesla giao chiếc Cybercab không vô lăng đầu tiên cho khách cá nhân, xe tự lái từ nhà máy về nhà chủ. Nhiều nước châu Á đẩy mạnh đưa robot vào đời sống vì thiếu lao động.",
      "why": "Robot đang chuyển từ trình diễn sang triển khai thật, và hình dạng giống người chưa chắc là lựa chọn đúng.",
      "todo": "Ưu tiên bài toán robot trong nhà máy và kho vận của khách hàng trước khi đầu tư vào robot hình người.",
      "sources": 5,
      "from": "VnExpress, IEEE Spectrum Robotics, The Verge, TechCrunch, Hugging Face Daily Papers",
      "links": [
        {
          "source": "VnExpress",
          "title": "Loạt nước châu Á chạy đua đưa robot vào đời sống",
          "url": "https://vnexpress.net/loat-nuoc-chau-a-chay-dua-dua-robot-vao-doi-song-5158620.html"
        },
        {
          "source": "IEEE Spectrum Robotics",
          "title": "Humanoid Robots Take a Step Back From Legs",
          "url": "https://spectrum.ieee.org/wheeled-humanoid-robot"
        },
        {
          "source": "The Verge",
          "title": "Tesla delivers first steering-wheel-less Cybercab to private buyer",
          "url": "https://www.theverge.com/transportation/1062349/tesla-first-autonomous-cybercab-private-delivery-austin-mkbhd-bet"
        },
        {
          "source": "TechCrunch",
          "title": "Tesla delivers its first Cybercab to a private customer",
          "url": "https://techcrunch.com/2026/12/23/tesla-delivers-its-first-cybercab-to-a-private-customer/"
        },
        {
          "source": "Hugging Face Daily Papers",
          "title": "Do as SIMON Says: Agentic Self-Improving Motion Synthesis for Humanoid Robots",
          "url": "https://huggingface.co/papers/2612.35514"
        },
        {
          "source": "IEEE Spectrum Robotics",
          "title": "The Top 5 Robotics Stories of 2026",
          "url": "https://spectrum.ieee.org/top-robots-stories-2026"
        }
      ]
    },
    {
      "id": 13,
      "field": 4,
      "priority": 2,
      "short": "SpaceX thu hồi Starship",
      "title": "SpaceX lần đầu thu hồi cả hai tầng tên lửa Starship",
      "what": "Trong một chuyến bay thử, SpaceX lần đầu thu hồi được cả tầng đẩy lẫn tàu Starship.",
      "why": "Tên lửa tái sử dụng hoàn toàn sẽ kéo chi phí phóng xuống, mở đường cho dịch vụ vệ tinh rẻ hơn.",
      "todo": "Theo dõi giá dịch vụ kết nối và dữ liệu vệ tinh cho các dự án ở vùng xa.",
      "number": {
        "value": "2 tầng",
        "meaning": "Lần đầu SpaceX thu hồi cả tầng đẩy và tàu Starship trong một chuyến bay"
      },
      "sources": 3,
      "from": "CNBC Technology, VnExpress, TechCrunch",
      "links": [
        {
          "source": "CNBC Technology",
          "title": "SpaceX recovers Starship’s booster and spacecraft for the first time in test flight",
          "url": "https://www.cnbc.com/2026/12/22/spacex-wraps-starship-test-flight-with-recovery-of-booster-and-rocket.html"
        },
        {
          "source": "VnExpress",
          "title": "SpaceX lập kỳ tích lần đầu bắt thành công cả hai tầng tên lửa Starship",
          "url": "https://vnexpress.net/spacex-lap-ky-tich-lan-dau-bat-thanh-cong-ca-hai-tang-ten-lua-starship-5159085.html"
        },
        {
          "source": "TechCrunch",
          "title": "SpaceX recovered Starship and its booster together for the first time",
          "url": "https://techcrunch.com/2026/12/22/spacex-recovered-starship-and-its-booster-together-for-the-first-time/"
        },
        {
          "source": "VnExpress",
          "title": "Vì sao cú bắt kép Starship được ví như 'Chén Thánh' ngành tên lửa?",
          "url": "https://vnexpress.net/vi-sao-cu-bat-kep-starship-duoc-vi-nhu-chen-thanh-nganh-ten-lua-5159230.html"
        }
      ]
    }
  ]
};
