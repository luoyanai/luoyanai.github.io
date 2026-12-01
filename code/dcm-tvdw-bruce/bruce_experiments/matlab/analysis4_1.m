% 假设 woodstep 结构体包含了 time, woodstep_pitch 和 woodstep_roll 数据
time = woodstep.x;
pitch = woodstep.woodstep_pitch;
roll = woodstep.woodstep_roll;

% 创建一个新的图形窗口
figure;


% 画曲线图
plot(time, pitch, 'LineWidth', 2, 'Color','k'); % 绘制 woodstep_pitch 数据
hold on; % 保持图像，使下一次绘图在同一个坐标轴上
plot(time, roll, 'LineWidth', 2, 'Color','r'); % 绘制 woodstep_roll 数据
xlim([2.8,3.74])
% 设置坐标轴刻度宽度和字体大小
set(gca, 'LineWidth', 2, 'FontSize', 26);
% 设置坐标轴标签为空
xlabel('');
ylabel('');
legend('board\_pitch', 'board\_roll', 'Location', 'best','FontSize', 26);
% 设置四周的框框
box on; % 打开箱体线
set(gca, 'LineWidth', 1); % 设置框框的线宽为1

% 设置整个图像的背景色为白色
set(gcf, 'Color', 'white');

% 保存图形，可选的步骤
% saveas(gcf, 'woodstep_curves.png');
