set -e
nvcc -O2 -arch=sm_75 -o bench1 bench1.cu && ./bench1 | tee bench1.txt
nvcc -O2 -arch=sm_75 -o bench2 bench2.cu && ./bench2 | tee bench2.txt
nvcc -O2 -arch=sm_75 -o bench3 bench3.cu && ./bench3 | tee bench3.txt
nvcc -arch=sm_75 -o lab2 lab2.cu
python3 -c "from skimage import data; from PIL import Image; Image.fromarray(data.astronaut()).save('in.png')"
python3 conv.py to_data in.png in.data
printf "in.data\nout.data\n" | ./lab2
python3 conv.py to_png out.data out.png
nvcc -arch=sm_75 -o lab3 lab3.cu
python3 lab3_demo.py prepare && ./lab3 < in3.txt && python3 lab3_demo.py draw
{ lscpu | grep -E "Model name|^CPU\(s\)"; free -h | head -2; df -h / | tail -1;
  head -2 /etc/os-release; nvcc --version | tail -2; g++ --version | head -1; } | tee sys.txt
zip -q results.zip bench1.txt bench2.txt bench3.txt sys.txt in.png out.png in3.png out3.png
echo DONE
