// Aynı işi bağımsız parçalara bölen küçük iş parçacığı havuzu. Çağıran da çalışır; hata ilk çıkan parçadan gelir.
#pragma once

#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <exception>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

namespace simcore {

class Workers {
public:
    explicit Workers(int helpers) {
        for (int i = 0; i < helpers; ++i) threads_.emplace_back([this] { Loop(); });
    }
    ~Workers() {
        {
            const std::lock_guard lock(mutex_);
            stop_ = true;
        }
        wake_.notify_all();
        for (std::thread& thread : threads_) thread.join();
    }
    Workers(const Workers&) = delete;
    Workers& operator=(const Workers&) = delete;

    // work(i), i = 0 … count-1. Bütün parçalar bitince döner.
    void Run(std::size_t count, const std::function<void(std::size_t)>& work) {
        {
            const std::lock_guard lock(mutex_);
            work_ = &work;
            count_ = count;
            next_ = 0;
            error_ = nullptr;
            busy_ = threads_.size();
            ++round_;
        }
        wake_.notify_all();
        Drain();
        std::unique_lock lock(mutex_);
        done_.wait(lock, [this] { return busy_ == 0; });
        work_ = nullptr;
        if (error_) std::rethrow_exception(error_);
    }

private:
    void Loop() {
        std::uint64_t seen = 0;
        for (;;) {
            {
                std::unique_lock lock(mutex_);
                wake_.wait(lock, [&] { return stop_ || round_ != seen; });
                if (stop_) return;
                seen = round_;
            }
            Drain();
            const std::lock_guard lock(mutex_);
            if (--busy_ == 0) done_.notify_one();
        }
    }
    void Drain() {
        for (std::size_t i; (i = next_.fetch_add(1)) < count_;) {
            try {
                (*work_)(i);
            } catch (...) {
                const std::lock_guard lock(mutex_);
                if (!error_) error_ = std::current_exception();
            }
        }
    }

    std::vector<std::thread> threads_;
    std::mutex mutex_;
    std::condition_variable wake_, done_;
    const std::function<void(std::size_t)>* work_ = nullptr;
    std::atomic<std::size_t> next_{0};
    std::size_t count_ = 0, busy_ = 0;
    std::uint64_t round_ = 0;
    std::exception_ptr error_;
    bool stop_ = false;
};

}  // namespace simcore
