package es.udc.bjjapp.backend.model.services;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;
import software.amazon.awssdk.services.s3.presigner.model.GetObjectPresignRequest;
import software.amazon.awssdk.services.s3.presigner.model.PutObjectPresignRequest;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;

import java.net.URI;
import java.time.Duration;
import java.util.UUID;

@Service
public class StorageService {

    @Value("${project.r2.endpoint:}")
    private String endpoint;

    @Value("${project.r2.access-key-id:}")
    private String accessKeyId;

    @Value("${project.r2.secret-access-key:}")
    private String secretAccessKey;

    @Value("${project.r2.bucket:}")
    private String bucket;

    @Value("${project.storage.provider:local}")
    private String provider;

    public boolean isR2Enabled() {
        return "r2".equals(provider)
                && endpoint != null && !endpoint.isBlank()
                && accessKeyId != null && !accessKeyId.isBlank();
    }

    public String generateObjectKey(String originalFilename) {
        String ext = "";
        if (originalFilename != null && originalFilename.contains(".")) {
            ext = originalFilename.substring(originalFilename.lastIndexOf('.'));
        }
        return "videos/" + UUID.randomUUID() + ext;
    }

    public String presignUpload(String objectKey, String contentType, Duration expiry) {
        try (S3Presigner presigner = buildPresigner()) {
            PutObjectRequest putReq = PutObjectRequest.builder()
                    .bucket(bucket)
                    .key(objectKey)
                    .contentType(contentType)
                    .build();
            PutObjectPresignRequest presignReq = PutObjectPresignRequest.builder()
                    .signatureDuration(expiry)
                    .putObjectRequest(putReq)
                    .build();
            return presigner.presignPutObject(presignReq).url().toString();
        }
    }

    public String presignDownload(String objectKey, Duration expiry) {
        try (S3Presigner presigner = buildPresigner()) {
            GetObjectRequest getReq = GetObjectRequest.builder()
                    .bucket(bucket)
                    .key(objectKey)
                    .build();
            GetObjectPresignRequest presignReq = GetObjectPresignRequest.builder()
                    .signatureDuration(expiry)
                    .getObjectRequest(getReq)
                    .build();
            return presigner.presignGetObject(presignReq).url().toString();
        }
    }

    public void delete(String objectKey) {
        try (S3Client client = buildClient()) {
            client.deleteObject(DeleteObjectRequest.builder().bucket(bucket).key(objectKey).build());
        }
    }

    private S3Client buildClient() {
        return S3Client.builder()
                .endpointOverride(URI.create(endpoint))
                .credentialsProvider(StaticCredentialsProvider.create(
                        AwsBasicCredentials.create(accessKeyId, secretAccessKey)))
                .region(Region.of("auto"))
                .build();
    }

    private S3Presigner buildPresigner() {
        return S3Presigner.builder()
                .endpointOverride(URI.create(endpoint))
                .credentialsProvider(StaticCredentialsProvider.create(
                        AwsBasicCredentials.create(accessKeyId, secretAccessKey)))
                .region(Region.of("auto"))
                .build();
    }
}
