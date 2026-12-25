/* Kỳ mẫu 19/01/2026 với bốn tin CES, mở bằng địa chỉ có ?ky=mau.
   Tin thật của tuần lấy từ ../issue.js qua from-issue.js; file này chỉ còn để xem lại giao diện tham chiếu.
   image: số 1 đến 4 chỉ ô ảnh trong assets/news.jpg (1 chip, 2 robot, 3 xe tự lái, 4 máy chủ). */
window.AUTOVTV_SAMPLE = {
  issue: {
    date: 'Thứ Hai, 19/01/2026',
    dateStage: 'Thứ Hai / 19.01.2026',
    event: 'CES 2026',
    note: 'Kỳ mẫu 19/01/2026. Hình minh họa AI, trình phát mô phỏng. Giọng đọc phụ thuộc thiết bị. Chọn một tin để xem nguồn.',
    other: { href: 'index.html', label: 'Xem tin tuần này' }
  },

  /* Phần mở đầu bản tin, phát trước bốn tin. */
  overview: {
    title: 'Bốn xu hướng từ CES 2026',
    summary: 'Từ chip AI đến robot hình người, đâu là những công nghệ đáng theo dõi sau CES 2026?',
    kicker: 'Giao ban thứ Hai',
    stageTitle: ['Điểm tin', 'công nghệ'],
    wideTitle: ['Toàn cảnh', 'CES 2026'],
    script: [
      'Kính chào quý vị đến với bản tin công nghệ của FPT.',
      'Tại CES năm nay, NVIDIA và AMD cùng giới thiệu hạ tầng mới cho trí tuệ nhân tạo.',
      'Trong khi đó, Hyundai lên kế hoạch đưa robot hình người vào nhà máy.',
      'Công nghệ xe tự lái cũng có thêm bộ công cụ mở. Mời quý vị theo dõi.'
    ]
  },

  stories: [
    {
      topic: 'Bán dẫn',
      chip: 'Chi phí AI',
      image: 1,
      short: 'NVIDIA ra mắt Rubin với sáu loại chip',
      title: 'NVIDIA kết hợp sáu loại chip trên nền tảng AI Rubin',
      summary: 'NVIDIA thiết kế đồng bộ CPU, GPU và các chip kết nối để giảm chi phí xử lý mỗi token khi chạy mô hình AI.',
      source: 'NVIDIA',
      date: '05/01/2026',
      body: [
        'Hệ thống Vera Rubin NVL72 kết hợp 72 GPU Rubin và 36 CPU Vera. Bốn loại chip còn lại đảm nhiệm việc kết nối, truyền dữ liệu và xử lý các tác vụ hạ tầng.',
        'NVIDIA cho biết chi phí trên mỗi token có thể giảm tới 10 lần so với Blackwell trong một số tác vụ suy luận. Mức tiết kiệm thực tế phụ thuộc vào mô hình và tải sử dụng.'
      ],
      fpt: 'Khi đánh giá hạ tầng AI cho khách hàng, FPT có thể so sánh chi phí trên mỗi triệu token ở cùng độ trễ và chất lượng đầu ra.',
      url: 'https://nvidianews.nvidia.com/news/rubin-platform-ai-supercomputer'
    },
    {
      topic: 'Robot',
      chip: 'Robot nhà máy',
      image: 2,
      short: 'Hyundai dự kiến đưa Atlas vào nhà máy từ 2028',
      title: 'Hyundai chọn nhà máy tại Georgia để triển khai robot Atlas',
      summary: 'Robot hình người của Boston Dynamics dự kiến bắt đầu với việc sắp xếp linh kiện theo trình tự sản xuất.',
      source: 'Hyundai',
      date: '15/01/2026',
      body: [
        'Tại CES, Hyundai giới thiệu phiên bản sản phẩm của Atlas và trình diễn một nguyên mẫu. Tập đoàn dự kiến đưa robot vào nhà máy theo từng công đoạn từ năm 2028.',
        'Nhà máy ở Savannah, bang Georgia, Mỹ được chọn cho bước đầu. Hyundai sẽ đánh giá kết quả trước khi mở rộng sang các công đoạn khác.'
      ],
      fpt: 'Dịch vụ tích hợp robot với hệ thống quản lý sản xuất có thể bắt đầu từ một công đoạn có thể đo thời gian và tỷ lệ sai sót.',
      url: 'https://www.hyundai.com/worldwide/en/newsroom/detail/hyundai-motor-group-marks-ces-2026-with-major-ai-robotics-announcements-and-accolades-0000001109'
    },
    {
      topic: 'Xe tự lái',
      chip: 'Xe tự lái',
      image: 3,
      short: 'NVIDIA mở bộ công cụ xe tự lái Alpamayo',
      title: 'Alpamayo giúp nhóm phát triển xe tự lái mô phỏng tình huống hiếm',
      summary: 'Bộ công cụ kết hợp mô hình AI có khả năng suy luận, môi trường mô phỏng và dữ liệu mở.',
      source: 'NVIDIA',
      date: '05/01/2026',
      body: [
        'NVIDIA công bố Alpamayo 1, trình mô phỏng AlpaSim và bộ dữ liệu Physical AI Open Datasets. Các thành phần này giúp nhóm nghiên cứu thử nghiệm cách xe nhận biết và xử lý tình huống.',
        'Trọng tâm là những trường hợp ít gặp trên đường. Nhà phát triển có thể tinh chỉnh mô hình và kiểm thử trong môi trường mô phỏng trước khi đánh giá thực địa.'
      ],
      fpt: 'Đội phần mềm ô tô có thể thử xây dựng thư viện tình huống giao thông Việt Nam để kiểm tra độ phù hợp của mô hình.',
      url: 'https://nvidianews.nvidia.com/news/alpamayo-autonomous-vehicle-development'
    },
    {
      topic: 'Hạ tầng AI',
      chip: 'Máy chủ AI',
      image: 4,
      short: 'AMD hé lộ hệ thống AI Helios',
      title: 'AMD giới thiệu thiết kế tủ máy chủ Helios cho trung tâm dữ liệu AI',
      summary: 'Helios kết hợp GPU Instinct MI455X và CPU EPYC Venice trong cùng một tủ máy chủ.',
      source: 'AMD',
      date: '05/01/2026',
      body: [
        'AMD giới thiệu trước kiến trúc Helios tại CES 2026. Hãng thiết kế hệ thống để tăng băng thông và sử dụng điện hiệu quả khi huấn luyện các mô hình lớn.',
        'AMD công bố mức hiệu năng AI tối đa 3 exaflop trên một tủ máy. Đây là thông số do nhà sản xuất đưa ra. Hiệu năng của từng ứng dụng cần được đo riêng.'
      ],
      fpt: 'Khi chọn cấu hình trung tâm dữ liệu, cần tính thêm năng lực làm mát và chi phí chuyển phần mềm sang nền tảng mới.',
      url: 'https://newsroom.amd.com/news/amd-and-its-partners-share-their-vision-for-ai-ev/'
    }
  ]
};
