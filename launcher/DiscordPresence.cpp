#include <discordpp.h>

#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <thread>
#include <unordered_map>

namespace {
std::atomic_bool running{true};

void stop(int) { running.store(false); }

std::unordered_map<std::string, std::string> arguments(int argc, char **argv) {
    std::unordered_map<std::string, std::string> result;
    for (int index = 1; index < argc; index += 2) {
        if (index + 1 >= argc || std::string(argv[index]).rfind("--", 0) != 0) {
            throw std::runtime_error("arguments must be --name value pairs");
        }
        result.emplace(std::string(argv[index]).substr(2), argv[index + 1]);
    }
    return result;
}

const std::string &required(const std::unordered_map<std::string, std::string> &args,
                            const std::string &name) {
    const auto found = args.find(name);
    if (found == args.end() || found->second.empty()) {
        throw std::runtime_error("missing --" + name);
    }
    return found->second;
}

void publish(discordpp::Client &client,
             const std::unordered_map<std::string, std::string> &args) {
    discordpp::ActivityAssets assets;
    assets.SetLargeImage(required(args, "large-image"));
    assets.SetLargeText(required(args, "large-text"));

    discordpp::ActivityTimestamps timestamps;
    const auto startSeconds = std::stoull(required(args, "start"));
    timestamps.SetStart(startSeconds * 1000);

    discordpp::Activity activity;
    activity.SetType(discordpp::ActivityTypes::Playing);
    activity.SetName(required(args, "name"));
    activity.SetDetails(required(args, "details"));
    activity.SetState(required(args, "state"));
    activity.SetAssets(assets);
    activity.SetTimestamps(timestamps);

    client.UpdateRichPresence(activity, [](discordpp::ClientResult result) {
        if (result.Successful()) {
            std::clog << "Discord Rich Presence published\n";
        } else {
            std::clog << "Discord Rich Presence update pending: " << result.ToString() << '\n';
        }
    });
}
} // namespace

int main(int argc, char **argv) {
    try {
        const auto args = arguments(argc, argv);
        const auto applicationId = std::stoull(required(args, "application-id"));

        std::signal(SIGINT, stop);
        std::signal(SIGTERM, stop);

        discordpp::Client client;
        client.SetApplicationId(applicationId);
        client.SetGameWindowPid(std::stoi(required(args, "game-pid")));
        publish(client, args);

        auto nextPublish = std::chrono::steady_clock::now() + std::chrono::seconds(15);
        while (running.load()) {
            discordpp::RunCallbacks();
            const auto now = std::chrono::steady_clock::now();
            if (now >= nextPublish) {
                // Re-publishing is cheap and restores the activity after Discord restarts.
                publish(client, args);
                nextPublish = now + std::chrono::seconds(15);
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(100));
        }

        client.ClearRichPresence();
        for (int count = 0; count < 5; ++count) {
            discordpp::RunCallbacks();
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
        }
        return 0;
    } catch (const std::exception &error) {
        std::cerr << "Discord Rich Presence: " << error.what() << '\n';
        return 2;
    }
}
