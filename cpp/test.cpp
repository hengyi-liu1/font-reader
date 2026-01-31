#include <iostream>

using namespace std;

int main() {
    int a = 1;
    if (true) {
        int a = 0;
    }
    cout << a << endl;
    return 0;
}